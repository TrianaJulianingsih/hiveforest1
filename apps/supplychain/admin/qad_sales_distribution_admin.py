from django.contrib import admin
from django.contrib.admin.utils import unquote
from django.db.models import Count
from django.http import Http404
from django.shortcuts import render
from django.urls import path, reverse
from django.utils.html import format_html

from apps.supplychain.models.manufacturing_models import (
    DeliveryOrder,
    Invoice,
    InvoiceItem,
    SalesOrder,
    SalesOrderItem,
    WorkOrder,
    WorkOrderComponent,
)
from apps.supplychain.services.qad_sd_access_service import has_qad_sd_access
from apps.supplychain.services.qad_sd_service import (
    INVOICE_ITEM_COLUMNS,
    QAD_SD_DATASETS,
    SALES_ORDER_ITEM_COLUMNS,
    WORK_ORDER_COMPONENT_COLUMNS,
    detail_lines_context,
)


def _column_fields(columns):
    return tuple(field for field, _label in columns)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: QAD Sales & Distribution admin                      ║
# ║  Type: ModelAdmin                                          ║
# ║  Purpose: Read-only header/detail views of QAD Sales       ║
# ║           Orders, Delivery Orders, Invoices and Work       ║
# ║           Orders, gated by CMS role access                 ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\admin\qad_sales_distribution_admin.py ║
# ║  Created: Oct/12-2026                                      ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class QadSalesDistributionAccessMixin:
    """QAD rows are synced from QAD, so the admin never edits them; viewing is
    granted through the role's CMS menu access instead of Django model perms."""

    qad_sd_access_key = None

    def _has_qad_sd_access(self, request):
        return has_qad_sd_access(request.user, self.qad_sd_access_key)

    def has_module_permission(self, request):
        return self._has_qad_sd_access(request)

    def has_view_permission(self, request, obj=None):
        return self._has_qad_sd_access(request)

    def has_add_permission(self, request, *args, **kwargs):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class QadDetailInline(QadSalesDistributionAccessMixin, admin.TabularInline):
    extra = 0
    can_delete = False
    show_change_link = False

    def get_readonly_fields(self, request, obj=None):
        return self.fields


class QadSalesDistributionAdmin(QadSalesDistributionAccessMixin, admin.ModelAdmin):
    list_per_page = 100
    header_fields = ()
    # Key in QAD_SD_DATASETS; header/detail datasets expand their changelist
    # rows into the detail lines.
    qad_sd_dataset = None

    @property
    def detail(self):
        return QAD_SD_DATASETS[self.qad_sd_dataset]["detail"]

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if self.detail:
            queryset = queryset.annotate(_detail_count=Count(self.detail["related_name"]))
        return queryset

    def get_list_display(self, request):
        list_display = tuple(super().get_list_display(request))
        if self.detail:
            list_display = ("detail_toggle",) + list_display
        return list_display

    @admin.display(description="Detail", ordering="_detail_count")
    def detail_toggle(self, obj):
        opts = self.model._meta
        url = reverse(f"admin:{opts.app_label}_{opts.model_name}_detail_lines", args=[obj.pk])
        return format_html(
            '<button type="button" class="qad-sd-toggle" data-url="{}" aria-expanded="false" '
            'title="Show / hide detail lines"><i class="fas fa-chevron-right"></i></button>'
            '<span class="badge badge-info qad-sd-count">{}</span>',
            url,
            obj._detail_count,
        )

    def get_urls(self):
        urls = super().get_urls()
        if not self.detail:
            return urls
        opts = self.model._meta
        return [
            path(
                "<path:object_id>/detail-lines/",
                self.admin_site.admin_view(self.detail_lines_view),
                name=f"{opts.app_label}_{opts.model_name}_detail_lines",
            ),
        ] + urls

    def detail_lines_view(self, request, object_id):
        if not self.has_view_permission(request):
            raise Http404
        obj = self.get_object(request, unquote(object_id))
        if obj is None:
            raise Http404

        opts = self.model._meta
        context = detail_lines_context(obj, self.qad_sd_dataset)
        context["change_url"] = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[obj.pk])
        return render(request, "qad_sd/detail_lines.html", context)

    def get_fieldsets(self, request, obj=None):
        header = tuple(self.header_fields)
        other = tuple(
            field.name
            for field in self.model._meta.fields
            if field.name not in header and not field.primary_key
        )
        return (
            ("Header", {"fields": header}),
            ("Header - Other QAD Fields", {"fields": other, "classes": ("collapse",)}),
        )


class SalesOrderItemInline(QadDetailInline):
    model = SalesOrderItem
    qad_sd_access_key = "salesorder"
    verbose_name = "Sales Order Item"
    verbose_name_plural = "Detail - Sales Order Items"
    fields = _column_fields(SALES_ORDER_ITEM_COLUMNS)
    ordering = ("sod_line",)


class InvoiceItemInline(QadDetailInline):
    model = InvoiceItem
    qad_sd_access_key = "invoice"
    verbose_name = "Invoice Item"
    verbose_name_plural = "Detail - Invoice Items"
    fields = _column_fields(INVOICE_ITEM_COLUMNS)
    ordering = ("idh_line",)


class WorkOrderComponentInline(QadDetailInline):
    model = WorkOrderComponent
    qad_sd_access_key = "workorder"
    verbose_name = "Work Order Component"
    verbose_name_plural = "Detail - Work Order Components"
    fields = _column_fields(WORK_ORDER_COMPONENT_COLUMNS)
    ordering = ("wod_op", "wod_part")


@admin.register(SalesOrder)
class SalesOrderAdmin(QadSalesDistributionAdmin):
    qad_sd_access_key = "salesorder"
    qad_sd_dataset = "sales-orders"
    change_list_template = "admin/supplychain/qad_sd/change_list.html"
    list_display = (
        "so_nbr",
        "so_domain",
        "so_cust",
        "so_bill",
        "so_ship",
        "so_site",
        "so_ord_date",
        "so_due_date",
        "so_curr",
        "destination",
        "qad_uat",
    )
    list_display_links = ("so_nbr",)
    list_filter = ("destination", "so_domain", "so_site", "so_ord_date")
    search_fields = ("so_nbr", "so_cust", "so_bill", "so_ship", "oid_so_mstr")
    date_hierarchy = "so_ord_date"
    ordering = ("-so_ord_date", "so_nbr")
    header_fields = (
        "oid_so_mstr",
        "so_nbr",
        "so_domain",
        "so_cust",
        "so_bill",
        "so_ship",
        "so_site",
        "so_ord_date",
        "so_req_date",
        "so_due_date",
        "so_ship_date",
        "so_curr",
        "so_cr_terms",
        "so_rmks",
        "destination",
        "source_file",
        "qad_cat",
        "qad_uat",
    )
    inlines = (SalesOrderItemInline,)


@admin.register(DeliveryOrder)
class DeliveryOrderAdmin(QadSalesDistributionAdmin):
    qad_sd_access_key = "deliveryorder"
    qad_sd_dataset = "delivery-orders"
    list_display = (
        "tr_nbr",
        "tr_line",
        "tr_domain",
        "tr_type",
        "tr_part",
        "tr_site",
        "tr_loc",
        "tr_lot",
        "tr_qty_loc",
        "tr_um",
        "tr_effdate",
        "tr_ship_date",
        "destination",
        "qad_uat",
    )
    list_display_links = ("tr_nbr",)
    list_filter = ("destination", "tr_domain", "tr_type", "tr_site", "tr_effdate")
    search_fields = ("tr_nbr", "tr_part", "tr_lot", "tr_ship_id", "tr_so_job", "oid_tr_hist")
    date_hierarchy = "tr_effdate"
    ordering = ("-tr_effdate", "tr_nbr", "tr_line")
    header_fields = (
        "oid_tr_hist",
        "tr_trnbr",
        "tr_nbr",
        "tr_line",
        "tr_domain",
        "tr_type",
        "tr_part",
        "tr_site",
        "tr_loc",
        "tr_lot",
        "tr_qty_loc",
        "tr_um",
        "tr_date",
        "tr_effdate",
        "tr_ship_date",
        "tr_ship_id",
        "tr_addr",
        "destination",
        "source_file",
        "qad_cat",
        "qad_uat",
    )


@admin.register(Invoice)
class InvoiceAdmin(QadSalesDistributionAdmin):
    qad_sd_access_key = "invoice"
    qad_sd_dataset = "invoices"
    change_list_template = "admin/supplychain/qad_sd/change_list.html"
    list_display = (
        "ih_inv_nbr",
        "ih_nbr",
        "ih_domain",
        "ih_cust",
        "ih_bill",
        "ih_site",
        "ih_inv_date",
        "ih_due_date",
        "ih_curr",
        "ih_invoicetotal",
        "destination",
        "qad_uat",
    )
    list_display_links = ("ih_inv_nbr",)
    list_filter = ("destination", "ih_domain", "ih_site", "ih_inv_date")
    search_fields = ("ih_inv_nbr", "ih_nbr", "ih_cust", "ih_bill", "oid_ih_hist")
    date_hierarchy = "ih_inv_date"
    ordering = ("-ih_inv_date", "ih_inv_nbr")
    header_fields = (
        "oid_ih_hist",
        "ih_inv_nbr",
        "ih_nbr",
        "ih_domain",
        "ih_cust",
        "ih_bill",
        "ih_ship",
        "ih_site",
        "ih_ord_date",
        "ih_inv_date",
        "ih_due_date",
        "ih_ship_date",
        "ih_curr",
        "ih_cr_terms",
        "ih_invoicetotal",
        "destination",
        "source_file",
        "qad_cat",
        "qad_uat",
    )
    inlines = (InvoiceItemInline,)


@admin.register(WorkOrder)
class WorkOrderAdmin(QadSalesDistributionAdmin):
    qad_sd_access_key = "workorder"
    qad_sd_dataset = "work-orders"
    change_list_template = "admin/supplychain/qad_sd/change_list.html"
    list_display = (
        "wo_nbr",
        "wo_lot",
        "wo_domain",
        "wo_part",
        "wo_site",
        "wo_status",
        "wo_qty_ord",
        "wo_qty_comp",
        "wo_qty_rjct",
        "wo_ord_date",
        "wo_rel_date",
        "wo_due_date",
        "destination",
        "qad_uat",
    )
    list_display_links = ("wo_nbr",)
    list_filter = ("destination", "wo_domain", "wo_site", "wo_status", "wo_ord_date")
    search_fields = ("wo_nbr", "wo_lot", "wo_part", "oid_wo_mstr")
    date_hierarchy = "wo_ord_date"
    ordering = ("-wo_ord_date", "wo_nbr")
    header_fields = (
        "oid_wo_mstr",
        "wo_nbr",
        "wo_lot",
        "wo_domain",
        "wo_part",
        "wo_site",
        "wo_status",
        "wo_qty_ord",
        "wo_qty_comp",
        "wo_qty_rjct",
        "wo_ord_date",
        "wo_rel_date",
        "wo_due_date",
        "wo_unit_cost",
        "wo_yield_pct",
        "destination",
        "source_file",
        "qad_cat",
        "qad_uat",
    )
    inlines = (WorkOrderComponentInline,)
