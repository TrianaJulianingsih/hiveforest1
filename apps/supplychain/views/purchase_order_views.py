# ============================================================
#  Name: Purchase Order Views
#  Type: Views (List, Detail, Create, Update, Delete, Import, AJAX)
#  Purpose: Purchase Order Export views & operations
# ------------------------------------------------------------
#  Path: apps/supplychain/views/purchase_order_views.py
#  Created: Sep/25-2026 by Faisal S
#  Updates: Oct/19-2026 - Refresh translation cache on view
#           Oct/20-2026 - Refactor permissions, security & logging
# ============================================================

from datetime import datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import transaction
from django.db.models import Count, Sum
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
    View,
)

from apps.base.models.location_models import Country
from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.base.utils.translation_utils import clear_translation_cache
from apps.supplychain.forms.purchase_order_forms import (
    POExportHeaderForm,
    POExportDetailFormSet,
    PurchaseOrderForm,
)
from apps.supplychain.models.purchase_order_models import (
    POExportHeader,
    POExportDetail,
    PurchaseOrderExportHeader,
    PurchaseOrderExportDetail,
    PurchaseOrder,
)
from apps.supplychain.services.purchase_order_import_service import PurchaseOrderImportService


class PurchaseOrderPermissionMixin:
    """Universal superadmin bypass and fallback permission check for PO Export."""

    def has_permission(self):
        user = self.request.user
        if getattr(user, "is_superuser", False):
            return True
        perm = getattr(self, "permission_required", None)
        if not perm:
            return True
        if isinstance(perm, (list, tuple)):
            for p in perm:
                if user.has_perm(p) or user.has_perm(p.replace("poexportheader", "purchaseorder")):
                    return True
            return False
        if user.has_perm(perm):
            return True
        fallback_perm = perm.replace("poexportheader", "purchaseorder")
        return user.has_perm(fallback_perm)


class PurchaseOrderListView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, ListView):
    model = POExportHeader
    template_name = "purchase_order/list.html"
    context_object_name = "purchase_orders"
    permission_required = "supplychain.view_poexportheader"

    def get(self, request, *args, **kwargs):
        clear_translation_cache("purchase_order")
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Purchase Order List",
            description="User accessed Purchase Order List view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            POExportHeader.objects.filter(deleted=False)
            .select_related("country", "currency", "customer", "incoterm")
            .annotate(
                total_qty=Sum("details__qty"),
                total_amount=Sum("details__total"),
                item_count=Count("details"),
            )
            .order_by("-purchase_date", "-cat")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        user = self.request.user
        is_super = getattr(user, "is_superuser", False)

        context["total_orders"] = qs.count()
        context["active_orders"] = qs.filter(status=1).count()

        # Calculate Total Quantity and Total Order Value from active details
        detail_aggregates = POExportDetail.objects.filter(
            header__in=qs,
            deleted=False,
        ).aggregate(
            sum_qty=Sum("qty"),
            sum_amount=Sum("total"),
        )
        context["total_qty"] = detail_aggregates["sum_qty"] or Decimal("0.00")
        context["total_amount"] = detail_aggregates["sum_amount"] or Decimal("0.00")
        context["overall_total"] = context["total_amount"]

        # Destination Countries count
        context["country_count"] = (
            qs.filter(country__isnull=False).values("country").distinct().count()
        )

        # Distinct Countries and Incoterms for filter dropdowns
        country_ids = qs.filter(country__isnull=False).values_list("country", flat=True).distinct()
        context["filter_countries"] = Country.objects.filter(pk__in=country_ids).order_by("name")
        context["filter_incoterms"] = (
            qs.filter(incoterm__isnull=False)
            .values_list("incoterm__code", flat=True)
            .distinct()
            .order_by("incoterm__code")
        )

        context["can_add"] = (
            is_super
            or user.has_perm("supplychain.add_poexportheader")
            or user.has_perm("supplychain.add_purchaseorder")
        )
        context["can_change"] = (
            is_super
            or user.has_perm("supplychain.change_poexportheader")
            or user.has_perm("supplychain.change_purchaseorder")
        )
        context["can_edit"] = context["can_change"]
        context["can_delete"] = (
            is_super
            or user.has_perm("supplychain.delete_poexportheader")
            or user.has_perm("supplychain.delete_purchaseorder")
        )
        return context



class PurchaseOrderDetailView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, DetailView):
    model = POExportHeader
    template_name = "purchase_order/detail.html"
    context_object_name = "po"
    permission_required = "supplychain.view_poexportheader"

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Purchase Order Detail",
            description=f"User viewed Purchase Order detail: {self.object.po_no}.",
            obj=self.object,
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            POExportHeader.objects.filter(deleted=False)
            .select_related("country", "currency", "customer", "incoterm", "cby", "uby")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        details = (
            self.object.details.filter(deleted=False)
            .select_related("distributoritem", "currency")
            .order_by("cat")
        )
        user = self.request.user
        is_super = getattr(user, "is_superuser", False)
        context["details"] = details
        context["total_qty"] = details.aggregate(sum_qty=Sum("qty"))["sum_qty"] or Decimal("0.00")
        context["grand_total"] = details.aggregate(sum_total=Sum("total"))["sum_total"] or Decimal("0.00")
        context["can_change"] = (
            is_super
            or user.has_perm("supplychain.change_poexportheader")
            or user.has_perm("supplychain.change_purchaseorder")
        )
        return context


class PurchaseOrderCreateView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, CreateView):
    model = POExportHeader
    form_class = POExportHeaderForm
    template_name = "purchase_order/form.html"
    success_url = reverse_lazy("supplychain:purchase_order_list")
    permission_required = "supplychain.add_poexportheader"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context["formset"] = POExportDetailFormSet(self.request.POST)
        else:
            context["formset"] = POExportDetailFormSet()
        return context

    def form_valid(self, form):
        context = self.get_context_data()
        formset = context["formset"]

        if not formset.is_valid():
            messages.error(
                self.request,
                _("Terdapat kesalahan pada item Purchase Order. Silakan periksa kembali input Anda."),
            )
            return self.form_invalid(form)

        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.cby = self.request.user
                self.object._request_user = self.request.user

                if not self.object.po_no or not self.object.coo_no:
                    auto_coo, auto_po = POExportHeader.generate_next_numbers(
                        country=self.object.country,
                        purchase_date=self.object.purchase_date,
                    )
                    if not self.object.coo_no:
                        self.object.coo_no = auto_coo
                    if not self.object.po_no:
                        self.object.po_no = auto_po

                self.object.save()

                formset.instance = self.object
                for detail_form in formset:
                    if detail_form.cleaned_data and not detail_form.cleaned_data.get("DELETE", False):
                        detail = detail_form.save(commit=False)
                        detail.header = self.object
                        detail.cby = self.request.user
                        detail._request_user = self.request.user
                        if not detail.currency:
                            detail.currency = self.object.currency
                        if detail.qty and detail.unit_price:
                            detail.total = Decimal(str(detail.qty)) * Decimal(str(detail.unit_price))
                        detail.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Purchase Order Create",
                description=f"User created Purchase Order: {self.object.po_no}.",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Purchase Order %(po_no)s berhasil dibuat.")
                % {"po_no": self.object.po_no},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Purchase Order Create",
                description=f"Failed to create Purchase Order: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal membuat Purchase Order: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class PurchaseOrderUpdateView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, UpdateView):
    model = POExportHeader
    form_class = POExportHeaderForm
    template_name = "purchase_order/form.html"
    success_url = reverse_lazy("supplychain:purchase_order_list")
    permission_required = "supplychain.change_poexportheader"

    def get_queryset(self):
        return POExportHeader.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context["formset"] = POExportDetailFormSet(
                self.request.POST, instance=self.object
            )
        else:
            context["formset"] = POExportDetailFormSet(instance=self.object)
        return context

    def form_valid(self, form):
        context = self.get_context_data()
        formset = context["formset"]

        if not formset.is_valid():
            messages.error(
                self.request,
                _("Terdapat kesalahan pada item Purchase Order. Silakan periksa kembali input Anda."),
            )
            return self.form_invalid(form)

        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.uby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

                formset.instance = self.object
                for detail_form in formset:
                    if detail_form.cleaned_data:
                        if detail_form.cleaned_data.get("DELETE", False):
                            if detail_form.instance.pk:
                                detail_form.instance.dby = self.request.user
                                detail_form.instance._request_user = self.request.user
                                detail_form.instance.delete()
                        else:
                            detail = detail_form.save(commit=False)
                            detail.header = self.object
                            if not detail.pk:
                                detail.cby = self.request.user
                            detail.uby = self.request.user
                            detail._request_user = self.request.user
                            if not detail.currency:
                                detail.currency = self.object.currency
                            if detail.qty and detail.unit_price:
                                detail.total = Decimal(str(detail.qty)) * Decimal(str(detail.unit_price))
                            detail.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Purchase Order Update",
                description=f"User updated Purchase Order: {self.object.po_no}.",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Purchase Order %(po_no)s berhasil diperbarui.")
                % {"po_no": self.object.po_no},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Purchase Order Update",
                description=f"Failed to update Purchase Order: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal memperbarui Purchase Order: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class PurchaseOrderDeleteView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, DeleteView):
    model = POExportHeader
    success_url = reverse_lazy("supplychain:purchase_order_list")
    permission_required = "supplychain.delete_poexportheader"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        po_no = self.object.po_no

        try:
            with transaction.atomic():
                self.object.dby = request.user
                self.object._request_user = request.user
                # Soft delete header
                self.object.delete()

                # Cascade soft delete all details under this header
                for detail in self.object.details.filter(deleted=False):
                    detail.dby = request.user
                    detail._request_user = request.user
                    detail.delete()

                SystemLogService.log(
                    request=request,
                    action=LogAction.DELETE,
                    module="SupplyChain",
                    feature="Purchase Order Soft Delete",
                    description=f"User soft deleted Purchase Order: {po_no}.",
                    obj=self.object,
                    status="SUCCESS",
                    log_type="SYSTEM",
                )
                messages.success(
                    request,
                    _("Purchase Order %(po_no)s berhasil dihapus.")
                    % {"po_no": po_no},
                )

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "success", "message": f"PO {po_no} deleted."})

            return HttpResponseRedirect(self.success_url)
        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Purchase Order Soft Delete",
                description=f"Failed to soft delete Purchase Order {po_no}: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(request, _("Gagal menghapus Purchase Order: %(error)s") % {"error": str(e)})
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "error", "message": str(e)}, status=400)
            return HttpResponseRedirect(self.success_url)


class PurchaseOrderTemplateView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, View):
    permission_required = "supplychain.view_poexportheader"

    def get(self, request, *args, **kwargs):
        excel_buffer = PurchaseOrderImportService.generate_excel_template()
        response = HttpResponse(
            excel_buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="Purchase_Order_Import_Template.xlsx"'
        return response


class PurchaseOrderImportView(LoginRequiredMixin, PurchaseOrderPermissionMixin, PermissionRequiredMixin, View):
    permission_required = "supplychain.add_poexportheader"

    def post(self, request, *args, **kwargs):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.headers.get("accept") == "application/json":
                return JsonResponse({"status": "error", "message": "No file uploaded."}, status=400)
            messages.error(request, _("Mohon pilih file Excel (.xlsx, .xls) atau CSV (.csv) terlebih dahulu."))
            return HttpResponseRedirect(reverse_lazy("supplychain:purchase_order_list"))

        dry_run = request.POST.get("dry_run") in ["1", "true", "True", True]

        try:
            result = PurchaseOrderImportService.process_import(
                uploaded_file, dry_run=dry_run, current_user=request.user
            )

            SystemLogService.log(
                request=request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Purchase Order Import",
                description=f"User executed PO import (dry_run={dry_run}): {result.get('message')}",
                status="SUCCESS" if result.get("status") == "success" else "FAILED",
                log_type="SYSTEM",
            )

            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.headers.get("accept") == "application/json":
                return JsonResponse(result)

            if result.get("status") == "success":
                messages.success(request, result.get("message"))
            else:
                messages.error(request, result.get("message"))

            return HttpResponseRedirect(reverse_lazy("supplychain:purchase_order_list"))

        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Purchase Order Import",
                description=f"Import failed with exception: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.headers.get("accept") == "application/json":
                return JsonResponse({"status": "error", "message": f"Error: {str(e)}"}, status=500)

            messages.error(request, f"Gagal mengimport file: {str(e)}")
            return HttpResponseRedirect(reverse_lazy("supplychain:purchase_order_list"))


@login_required
def get_next_purchase_order_numbers(request):
    """
    AJAX endpoint to auto calculate coo_no and po_no when country or purchase date changes.
    GET /supplychain/api/purchase-orders/next-numbers/?country_id=...&purchase_date=YYYY-MM-DD
    """
    user = request.user
    if not (
        getattr(user, "is_superuser", False)
        or user.has_perm("supplychain.view_poexportheader")
        or user.has_perm("supplychain.view_purchaseorder")
        or user.has_perm("supplychain.add_poexportheader")
        or user.has_perm("supplychain.change_poexportheader")
    ):
        return JsonResponse({"success": False, "error": "Permission denied."}, status=403)

    country_id = request.GET.get("country_id")
    purchase_date_str = request.GET.get("purchase_date")
    exclude_pk = request.GET.get("exclude_pk")

    if not country_id:
        return JsonResponse({"success": False, "error": "Country ID is required."})

    try:
        country = Country.objects.filter(pk=country_id).first()
        if not country:
            return JsonResponse({"success": False, "error": "Country not found."})

        p_date = None
        if purchase_date_str:
            try:
                p_date = datetime.strptime(purchase_date_str, "%Y-%m-%d").date()
            except ValueError:
                p_date = None

        coo_no, po_no = POExportHeader.generate_next_numbers(
            country=country,
            purchase_date=p_date,
            exclude_pk=exclude_pk if exclude_pk and str(exclude_pk).isdigit() else None,
        )

        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Purchase Order Auto Numbers",
            description=f"Generated next PO numbers: {po_no} (COO: {coo_no}) for {country.name}.",
            status="SUCCESS",
            log_type="SYSTEM",
        )

        return JsonResponse({
            "success": True,
            "status": "success",
            "coo_no": coo_no,
            "po_no": po_no,
            "country_code": country.code.upper() if country.code else "",
            "country_name": country.name,
        })
    except Exception as e:
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Purchase Order Auto Numbers",
            description=f"Error generating next PO numbers: {e}",
            status="FAILED",
            error_message=str(e),
            log_type="SYSTEM",
        )
        return JsonResponse({"success": False, "error": str(e)})
