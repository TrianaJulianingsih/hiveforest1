from decimal import Decimal
from django.contrib import messages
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

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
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


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderListView                                 ║
# ║  Type: ListView                                              ║
# ║  Purpose: Display all PO Export Headers in FE DataTable      ║
# ╟──────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/views/purchase_order_views.py        ║
# ║  Created: Sep/25-2026 by Faisal S                            ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = POExportHeader
    template_name = "purchase_order/list.html"
    context_object_name = "purchase_orders"
    permission_required = "supplychain.view_poexportheader"

    def has_permission(self):
        # Fallback permission check for both poexportheader and purchaseorder
        user = self.request.user
        return (
            user.has_perm("supplychain.view_poexportheader")
            or user.has_perm("supplychain.view_purchaseorder")
            or user.is_superuser
        )

    def get(self, request, *args, **kwargs):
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
            .select_related("country", "currency")
            .prefetch_related("details", "details__distributoritem")
            .order_by("-purchase_date", "-cat")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        qs = self.get_queryset()

        # Summary KPIs across all active export headers & details
        total_orders = qs.count()
        detail_qs = POExportDetail.objects.filter(header__in=qs, deleted=False)
        total_qty = detail_qs.aggregate(total_qty=Sum("qty"))["total_qty"] or 0
        total_amount = detail_qs.aggregate(total_amount=Sum("total"))["total_amount"] or 0
        country_count = qs.values("country").distinct().count()

        context["total_orders"] = total_orders
        context["total_qty"] = total_qty
        context["total_amount"] = total_amount
        context["country_count"] = country_count

        context["can_add"] = (
            user.has_perm("supplychain.add_poexportheader")
            or user.has_perm("supplychain.add_purchaseorder")
            or user.is_superuser
        )
        context["can_edit"] = (
            user.has_perm("supplychain.change_poexportheader")
            or user.has_perm("supplychain.change_purchaseorder")
            or user.is_superuser
        )
        context["can_delete"] = (
            user.has_perm("supplychain.delete_poexportheader")
            or user.has_perm("supplychain.delete_purchaseorder")
            or user.is_superuser
        )
        context["can_hard_delete"] = user.is_superuser or user.has_perm(
            "supplychain.hard_delete_purchaseorder"
        )
        return context


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderDetailView                               ║
# ║  Type: DetailView                                            ║
# ║  Purpose: View full details of a PO Export Header + Items    ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, DetailView
):
    model = POExportHeader
    template_name = "purchase_order/detail.html"
    context_object_name = "po"
    permission_required = "supplychain.view_poexportheader"

    def has_permission(self):
        user = self.request.user
        return (
            user.has_perm("supplychain.view_poexportheader")
            or user.has_perm("supplychain.view_purchaseorder")
            or user.is_superuser
        )

    def get_queryset(self):
        return POExportHeader.objects.filter(deleted=False).select_related(
            "country", "currency"
        ).prefetch_related("details", "details__distributoritem", "details__currency")

    def get(self, request, *args, **kwargs):
        po = self.get_object()
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Purchase Order Detail",
            description=f"User viewed Purchase Order: {po.po_no}.",
            obj=po,
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderCreateView                               ║
# ║  Type: CreateView                                            ║
# ║  Purpose: Create a new PO Export Header with Items           ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, CreateView
):
    model = POExportHeader
    form_class = POExportHeaderForm
    template_name = "purchase_order/form.html"
    success_url = reverse_lazy("supplychain:purchase_order_list")
    permission_required = "supplychain.add_poexportheader"

    def has_permission(self):
        user = self.request.user
        return (
            user.has_perm("supplychain.add_poexportheader")
            or user.has_perm("supplychain.add_purchaseorder")
            or user.is_superuser
        )

    def get_context_data(self, **kwargs):
        data = super().get_context_data(**kwargs)
        if self.request.POST:
            data["formset"] = POExportDetailFormSet(self.request.POST)
        else:
            data["formset"] = POExportDetailFormSet()
        return data

    def form_valid(self, form):
        context = self.get_context_data()
        formset = context["formset"]

        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        with transaction.atomic():
            obj = form.save(commit=False)
            obj._request_user = self.request.user
            obj.save()

            formset.instance = obj
            for detail_form in formset:
                if detail_form.cleaned_data and not detail_form.cleaned_data.get("DELETE", False):
                    detail_obj = detail_form.save(commit=False)
                    detail_obj._request_user = self.request.user
                    detail_obj.save()
            formset.save_m2m()

        SystemLogService.log(
            request=self.request,
            action=LogAction.CREATE,
            module="SupplyChain",
            feature="Purchase Order Create",
            description=f"User created Purchase Order: {obj.po_no} with {obj.items_count} items.",
            obj=obj,
            status="SUCCESS",
            log_type="SYSTEM",
        )

        messages.success(
            self.request,
            _("Purchase Order %(po_no)s berhasil dibuat!")
            % {"po_no": obj.po_no},
        )
        return HttpResponseRedirect(self.success_url)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderUpdateView                               ║
# ║  Type: UpdateView                                            ║
# ║  Purpose: Update an existing PO Export Header with Items     ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, UpdateView
):
    model = POExportHeader
    form_class = POExportHeaderForm
    template_name = "purchase_order/form.html"
    success_url = reverse_lazy("supplychain:purchase_order_list")
    permission_required = "supplychain.change_poexportheader"

    def has_permission(self):
        user = self.request.user
        return (
            user.has_perm("supplychain.change_poexportheader")
            or user.has_perm("supplychain.change_purchaseorder")
            or user.is_superuser
        )

    def get_queryset(self):
        return POExportHeader.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        data = super().get_context_data(**kwargs)
        if self.request.POST:
            data["formset"] = POExportDetailFormSet(self.request.POST, instance=self.object)
        else:
            data["formset"] = POExportDetailFormSet(
                instance=self.object,
                queryset=self.object.details.filter(deleted=False)
            )
        return data

    def form_valid(self, form):
        context = self.get_context_data()
        formset = context["formset"]

        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        with transaction.atomic():
            obj = form.save(commit=False)
            obj._request_user = self.request.user
            obj.save()

            formset.instance = obj
            formset.save()

        SystemLogService.log(
            request=self.request,
            action=LogAction.UPDATE,
            module="SupplyChain",
            feature="Purchase Order Update",
            description=f"User updated Purchase Order: {obj.po_no}.",
            obj=obj,
            status="SUCCESS",
            log_type="SYSTEM",
        )

        messages.success(
            self.request,
            _("Purchase Order %(po_no)s berhasil diperbarui!")
            % {"po_no": obj.po_no},
        )
        return HttpResponseRedirect(self.success_url)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderDeleteView                               ║
# ║  Type: DeleteView                                            ║
# ║  Purpose: Soft delete / Delete a Purchase Order Header       ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderDeleteView(
    LoginRequiredMixin, PermissionRequiredMixin, DeleteView
):
    model = POExportHeader
    success_url = reverse_lazy("supplychain:purchase_order_list")
    permission_required = "supplychain.delete_poexportheader"

    def has_permission(self):
        user = self.request.user
        return (
            user.has_perm("supplychain.delete_poexportheader")
            or user.has_perm("supplychain.delete_purchaseorder")
            or user.is_superuser
        )

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object._request_user = request.user
        po_no = self.object.po_no

        is_hard_delete = request.POST.get("hard_delete") == "true"

        if is_hard_delete and (
            request.user.is_superuser
            or request.user.has_perm("supplychain.hard_delete_purchaseorder")
        ):
            self.object.hard_delete()
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Purchase Order Hard Delete",
                description=f"User permanently deleted Purchase Order: {po_no}.",
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("Purchase Order %(po_no)s berhasil dihapus permanen.")
                % {"po_no": po_no},
            )
        else:
            self.object.delete()  # soft delete
            # Also soft-delete children details
            self.object.details.all().delete()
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


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderTemplateView                             ║
# ║  Type: View                                                  ║
# ║  Purpose: Download Excel template for PO import              ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderTemplateView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "supplychain.view_poexportheader"

    def has_permission(self):
        user = self.request.user
        return (
            user.has_perm("supplychain.view_poexportheader")
            or user.has_perm("supplychain.view_purchaseorder")
            or user.is_superuser
        )

    def get(self, request, *args, **kwargs):
        excel_buffer = PurchaseOrderImportService.generate_excel_template()
        response = HttpResponse(
            excel_buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="Purchase_Order_Import_Template.xlsx"'
        return response


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: PurchaseOrderImportView                               ║
# ║  Type: View                                                  ║
# ║  Purpose: Import Excel/CSV files into PO Export models        ║
# ╚══════════════════════════════════════════════════════════════╝
class PurchaseOrderImportView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "supplychain.add_poexportheader"

    def has_permission(self):
        user = self.request.user
        return (
            user.has_perm("supplychain.add_poexportheader")
            or user.has_perm("supplychain.add_purchaseorder")
            or user.is_superuser
        )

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
