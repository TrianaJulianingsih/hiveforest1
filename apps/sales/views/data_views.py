# ============================================================
#  Name: Sales Data Views (Outlet & Distributor)
#  Type: View
#  Purpose: Views for Outlet listing, AJAX, edit, and delete
# ╟╢
#  Path: apps/sales/views/data_views.py
#  Created: 2024-05-15 by Setiadji
#  Updates: 2026-10-19 - Added outlet edit & soft delete
# ============================================================

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse, HttpResponseForbidden
from django.db.models import Q
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from apps.sales.models.customer_models import Outlet
from apps.supplychain.models.distributions_models import Distributor
from apps.base.services.system_log_service import SystemLogService
from apps.base.models.system_log_models import LogAction
from apps.sales.forms.outlet_forms import OutletForm


def has_outlet_permission(user, perm_codename):
    """Check permission with universal superadmin bypass."""
    if user.is_superuser:
        return True
    return user.has_perm(f"sales.{perm_codename}")


@login_required
def outlet_list_view(request):
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="Outlet List",
        description="User accessed Outlet List page.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    distributors = Distributor.objects.filter(deleted=False)
    last_sync = Outlet.objects.filter(deleted=False).order_by("-cat").values_list("cat", flat=True).first()
    outlets = Outlet.objects.filter(deleted=False).select_related('branch', 'customer', 'distributor', 'custtype', 'outletgroup').all()[:100]
    return render(
        request,
        'sales/outlet_list.html',
        {
            'page_title': 'Outlet List',
            'outlet_list': outlets,
            'distributors': distributors,
            'last_sync': last_sync,
        }
    )

@login_required
def distributor_data(request):
    is_json = (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or request.GET.get("format") == "json"
        or (
            "application/json" in request.headers.get("Accept", "")
            and "text/html" not in request.headers.get("Accept", "")
        )
    )

    if is_json:
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="Sales",
            feature="Distributor Data API",
            description="User fetched distributor list data.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        distributors = Distributor.objects.filter(deleted=False)
        data = [{"id": distributor.id, "text": distributor.initial or distributor.name} for distributor in distributors]
        return JsonResponse(data, safe=False)

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="Distributor Data API",
        description="User accessed Distributor directory page.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    distributors = Distributor.objects.filter(deleted=False).select_related("company").order_by("code", "name")
    total_count = distributors.count()
    active_count = distributors.filter(status=1).count()
    inactive_count = total_count - active_count

    return render(
        request,
        "sales/distributor_list.html",
        {
            "distributors": distributors,
            "total_count": total_count,
            "active_count": active_count,
            "inactive_count": inactive_count,
            "page_title": _("Distributor List"),
        },
    )

def build_or_filter(field_lookup, values):
    q_objects = Q()
    for val in values.split("|"):
        val = val.strip()
        if val:
            q_objects |= Q(**{field_lookup: val})
    return q_objects

@login_required
def outlet_ajax(request):
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="Outlet AJAX Data",
        description="User requested Outlet datatable via AJAX.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    draw = int(request.GET.get('draw', 1))
    start = int(request.GET.get('start', 0))
    length = int(request.GET.get('length', 10))

    # Start with full queryset, optimized with select_related (exclude soft-deleted)
    queryset = Outlet.objects.filter(deleted=False).select_related(
        'distributor', 'branch', 'custtype', 'customer', 'outletgroup'
    )

    # Global search
    search_value = request.GET.get('search[value]', '').strip()
    if search_value:
        queryset = queryset.filter(
            Q(name__icontains=search_value) |
            Q(code__icontains=search_value) |
            Q(distributor__initial__icontains=search_value) |
            Q(branch__name__icontains=search_value) |
            Q(custtype__code__icontains=search_value) |
            Q(customer__name__icontains=search_value) |
            Q(outletgroup__name__icontains=search_value) |
            Q(address__icontains=search_value)
        )

    # Column filter: Outlet, Distributor
    name_colfilter = request.GET.get("columns[3][search][value]")
    if name_colfilter:
        queryset = queryset.filter(build_or_filter("name__icontains", name_colfilter))

    distributor_colfilter = request.GET.get("columns[4][search][value]")
    if distributor_colfilter:
        queryset = queryset.filter(build_or_filter("distributor__initial__icontains", distributor_colfilter))

    branch_colfilter = request.GET.get("columns[5][search][value]")
    if branch_colfilter:
        queryset = queryset.filter(build_or_filter("branch__name__icontains", branch_colfilter))

    custtype_colfilter = request.GET.get("columns[6][search][value]")
    if custtype_colfilter:
        queryset = queryset.filter(build_or_filter("custtype__code__icontains", custtype_colfilter))

    customer_colfilter = request.GET.get("columns[7][search][value]")
    if customer_colfilter:
        queryset = queryset.filter(build_or_filter("customer__name__icontains", customer_colfilter))

    outletgroup_colfilter = request.GET.get("columns[8][search][value]")
    if outletgroup_colfilter:
        queryset = queryset.filter(build_or_filter("outletgroup__name__icontains", outletgroup_colfilter))

    address_colfilter = request.GET.get("columns[11][search][value]")
    if address_colfilter:
        queryset = queryset.filter(build_or_filter("address__icontains", address_colfilter))

    # 🧭 Ordering
    order_col_index = request.GET.get('order[0][column]', '3')  # default to 'name' column
    order_dir = request.GET.get('order[0][dir]', 'asc')
    column_map = {
        '1': 'id',
        '2': 'code',
        '3': 'name',
        '4': 'distributor__initial',
        '5': 'branch__name',
        '6': 'custtype__code',
        '7': 'customer__name',
        '8': 'outletgroup__name',
        '9': 'code1',
        '10': 'code2',
        '11': 'address',
    }
    order_field = column_map.get(order_col_index, 'name')
    if order_dir == 'desc':
        order_field = '-' + order_field
    queryset = queryset.order_by(order_field)
    
    # 📊 Total after filter
    total_filtered = queryset.count()

    # 📦 Paginate after filtering
    queryset = queryset[start:start + length]

    # ✅ Prepare data
    data = []
    for outlet in queryset:
        data.append({
            'id': outlet.id,
            'code': outlet.code,
            'name': outlet.name,
            'distributor': outlet.distributor.initial if outlet.distributor else '',
            'branch': outlet.branch.name if outlet.branch else '',
            'type': outlet.custtype.code if outlet.custtype else '',
            'customer': outlet.customer.name if outlet.customer else '',
            'group': outlet.outletgroup.name if outlet.outletgroup else '',
            'code1': outlet.code1,
            'code2': outlet.code2,
            'address': outlet.address,
        })

    return JsonResponse({
        'draw': draw,
        'recordsTotal': Outlet.objects.filter(deleted=False).count(),
        'recordsFiltered': total_filtered,
        'data': data  # Return as a list of objects, not a list of lists
    })


@login_required
def outlet_edit_view(request, pk):
    """View to edit an existing distributor outlet."""
    if not has_outlet_permission(request.user, "change_outlet"):
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="Sales",
            feature="Outlet Edit",
            description=f"User unauthorized to edit Outlet ID {pk}.",
            status="FAILED",
            log_type="SYSTEM",
        )
        return HttpResponseForbidden("You do not have permission to edit this outlet.")

    outlet = get_object_or_404(Outlet, pk=pk)

    if request.method == "POST":
        form = OutletForm(request.POST, instance=outlet)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.uby = request.user
            obj.uat = timezone.now()
            obj.save()

            SystemLogService.log(
                request=request,
                action=LogAction.UPDATE,
                module="Sales",
                feature="Outlet Edit",
                description=f"User updated Outlet: {obj.name} ({obj.code}).",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(request, _("Outlet successfully updated."))
            return redirect("sales:outlet_list")
        else:
            messages.error(request, _("Please correct the errors below."))
    else:
        form = OutletForm(instance=outlet)
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="Sales",
            feature="Outlet Edit",
            description=f"User viewed Outlet Edit form for {outlet.name} (ID: {outlet.pk}).",
            obj=outlet,
            status="SUCCESS",
            log_type="SYSTEM",
        )

    return render(
        request,
        "sales/outlet_form.html",
        {
            "form": form,
            "outlet": outlet,
            "page_title": _("Edit Outlet"),
        },
    )


@login_required
@require_POST
def outlet_delete_view(request, pk):
    """Soft delete an outlet with activity logging and SweetAlert feedback."""
    if not has_outlet_permission(request.user, "delete_outlet"):
        SystemLogService.log(
            request=request,
            action=LogAction.DELETE,
            module="Sales",
            feature="Outlet Delete",
            description=f"User unauthorized to delete Outlet ID {pk}.",
            status="FAILED",
            log_type="SYSTEM",
        )
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": "Permission denied."}, status=403)
        return HttpResponseForbidden("You do not have permission to delete this outlet.")

    outlet = get_object_or_404(Outlet, pk=pk)
    outlet_name = outlet.name
    outlet_code = outlet.code

    # Soft Delete Only (Data Preservation)
    outlet.deleted = True
    outlet.dat = timezone.now()
    outlet.dby = request.user
    outlet.save()

    SystemLogService.log(
        request=request,
        action=LogAction.DELETE,
        module="Sales",
        feature="Outlet Delete",
        description=f"User soft deleted Outlet: {outlet_name} ({outlet_code}).",
        obj=outlet,
        status="SUCCESS",
        log_type="SYSTEM",
    )

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"status": "success", "message": str(_("Outlet successfully deleted."))})

    messages.success(request, _("Outlet successfully deleted."))
    return redirect("sales:outlet_list")

