from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django import forms
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from apps.base.models.permission_models import CMSPermission
from apps.cms.models import MenuItem
from apps.sales.models.customer_models import Customer, CustomerType, Outlet
from apps.sales.models.sales_models import SellingOut
from apps.sales.outlet_customer_sync_worker import start_outlet_customer_sync


def _require_outlet_menu_access(user):
    menu = MenuItem.objects.filter(
        code="CMS-MENU-SM-OUT", status=1, deleted=False
    ).first()
    if menu is None or not CMSPermission.has_permission(user, menu=menu):
        raise PermissionDenied("You do not have access to the Outlet menu.")


class NewCustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ("name", "custtype", "code", "initial", "shortname")
        widgets = {
            field: forms.TextInput(attrs={"class": "form-control"})
            for field in ("name", "code", "initial", "shortname")
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].required = True
        self.fields["custtype"].required = True
        self.fields["custtype"].queryset = CustomerType.objects.filter(
            status=1, deleted=False
        ).order_by("name")
        self.fields["custtype"].widget.attrs["class"] = "form-control"

    def clean_code(self):
        return self.cleaned_data["code"] or None


def _link_outlet_customer(outlet, customer, user):
    outlet.customer = customer
    outlet.save(user=user, update_fields=["customer", "uat", "uby"])
    transaction.on_commit(lambda: start_outlet_customer_sync(outlet.pk))


@login_required
def sellingout_missing_customers(request):
    _require_outlet_menu_access(request.user)
    filters = {
        key: request.GET.get(key, "").strip()[:100]
        for key in ("outlet", "code", "city", "distributor")
    }
    outlets = (
        Outlet.objects.filter(customer__isnull=True, deleted=False)
        .annotate(
            has_sales=Exists(
                SellingOut.objects.filter(
                    outlet_id=OuterRef("pk"), status=1, deleted=False
                )
            )
        )
        .filter(has_sales=True)
        .select_related("distributor", "branch")
        .order_by("id")
    )
    branch_options = (
        outlets.order_by().exclude(branch__shortname__isnull=True)
        .exclude(branch__shortname="")
        .values_list("branch__shortname", flat=True).distinct().order_by("branch__shortname")
    )
    distributor_options = (
        outlets.order_by().filter(distributor__isnull=False)
        .values_list("distributor_id", "distributor__name")
        .distinct().order_by("distributor__name")
    )
    if filters["outlet"]:
        outlets = outlets.filter(name__icontains=filters["outlet"])
    if filters["code"]:
        outlets = outlets.filter(
            Q(code__icontains=filters["code"])
            | Q(code1__icontains=filters["code"])
        )
    if filters["city"]:
        outlets = outlets.filter(branch__shortname__iexact=filters["city"])
    if filters["distributor"]:
        distributor_id = filters["distributor"]
        outlets = (
            outlets.filter(distributor_id=int(distributor_id))
            if distributor_id.isdecimal() and len(distributor_id) <= 10
            and int(distributor_id) <= 2147483647
            else outlets.none()
        )
    page = Paginator(outlets, 25).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    return render(
        request,
        "sales/sellingout_customers/list.html",
        {
            "page": page, "filters": filters, "filter_query": query.urlencode(),
            "branch_options": branch_options, "distributor_options": distributor_options,
            "title": _("Missing Customer Mapping"),
        },
    )


@login_required
def sellingout_assign_customer(request, outlet_id):
    _require_outlet_menu_access(request.user)
    modal_mode = request.GET.get("modal") == "1" or request.POST.get("modal") == "1"
    outlet = get_object_or_404(
        Outlet, pk=outlet_id, customer__isnull=True, deleted=False
    )
    if not SellingOut.objects.filter(
        outlet_id=outlet_id, status=1, deleted=False
    ).exists():
        messages.info(request, _("No active Selling Out transactions for this outlet."))
        return redirect("sales:sellingout_missing_customers")

    create_action = request.method == "POST" and request.POST.get("action") == "create"
    create_form = NewCustomerForm(
        request.POST if create_action else None,
        initial={"name": outlet.name, "custtype": outlet.custtype_id},
    )
    form_error = ""

    if create_action and create_form.is_valid():
        try:
            with transaction.atomic():
                outlet = get_object_or_404(
                    Outlet.objects.select_for_update(),
                    pk=outlet_id, customer__isnull=True, deleted=False,
                )
                customer = create_form.save(commit=False)
                customer.save(user=request.user)
                _link_outlet_customer(outlet, customer, request.user)
        except (IntegrityError, ValueError):
            create_form.add_error(None, _("Could not create customer. Check the code."))
        else:
            messages.success(request, _("Customer linked. Selling Out sync is in progress."))
            if modal_mode:
                return JsonResponse({"saved": True})
            return redirect("sales:sellingout_missing_customers")

    elif request.method == "POST" and not create_action:
        customer_id = request.POST.get("customer_id", "")
        customer = (
            Customer.objects.filter(pk=customer_id, status=1, deleted=False).first()
            if customer_id.isdecimal()
            else None
        )
        if customer is None:
            form_error = _("Choose a valid customer.")
        else:
            with transaction.atomic():
                outlet = get_object_or_404(
                    Outlet.objects.select_for_update(),
                    pk=outlet_id,
                    customer__isnull=True,
                    deleted=False,
                )
                _link_outlet_customer(outlet, customer, request.user)
            messages.success(request, _("Customer linked. Selling Out sync is in progress."))
            if modal_mode:
                return JsonResponse({"saved": True})
            return redirect("sales:sellingout_missing_customers")

    search = (request.POST.get("q") or request.GET.get("q") or "").strip()[:100]
    province = (request.POST.get("province") or request.GET.get("province") or "").strip()[:100]
    available_customers = Customer.objects.filter(status=1, deleted=False)
    province_options = (
        available_customers.filter(regency__province__isnull=False)
        .values_list("regency__province_id", "regency__province__name")
        .distinct().order_by("regency__province__name")
    )
    customers = []
    searched = len(search) >= 2 or bool(province)
    if searched:
        customers = available_customers
        if len(search) >= 2:
            customers = customers.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(initial__icontains=search)
            )
        if province:
            customers = (
                customers.filter(regency__province_id=int(province))
                if province.isdecimal() and len(province) <= 10 and int(province) <= 2147483647
                else customers.none()
            )
        customers = (
            customers
            .select_related("regency", "custtype")
            .prefetch_related(Prefetch(
                "outlet_set",
                queryset=Outlet.objects.filter(deleted=False)
                .select_related("branch", "distributor")
                .order_by("name", "id"),
                to_attr="linked_outlets",
            ))
            .order_by("name", "id")[:25]
        )

    return render(
        request,
        (
            "sales/sellingout_customers/_assign_content.html"
            if modal_mode else "sales/sellingout_customers/assign.html"
        ),
        {
            "outlet": outlet,
            "customers": customers,
            "create_form": create_form,
            "form_error": form_error,
            "modal_mode": modal_mode,
            "search": search,
            "province": province,
            "province_options": province_options,
            "searched": searched,
            "title": _("Assign Customer"),
        },
        status=400 if request.method == "POST" else 200,
    )
