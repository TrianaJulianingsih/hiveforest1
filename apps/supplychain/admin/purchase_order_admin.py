from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from import_export import resources, fields
from import_export.admin import ImportExportModelAdmin
from import_export.formats.base_formats import CSV, XLSX
from import_export.widgets import ForeignKeyWidget

from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import MassActionMixin
from apps.base.models.location_models import Country
from apps.base.models.currency_models import Currency
from apps.supplychain.models.distributions_models import DistributorItem
from apps.supplychain.models.purchase_order_models import (
    POExportHeader,
    POExportDetail,
    PurchaseOrderExportHeader,
    PurchaseOrderExportDetail,
)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportHeaderResource                                ║
# ║  Type: ModelResource                                         ║
# ║  Purpose: Import & Export for POExportHeader                 ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportHeaderResource(resources.ModelResource):
    country = fields.Field(
        column_name="country",
        attribute="country",
        widget=ForeignKeyWidget(Country, "name"),
    )
    currency = fields.Field(
        column_name="currency",
        attribute="currency",
        widget=ForeignKeyWidget(Currency, "code"),
    )

    class Meta:
        model = POExportHeader
        import_id_fields = ["po_no"]
        fields = (
            "po_no",
            "po_id",
            "country",
            "purchase_date",
            "coo_no",
            "coo_date",
            "currency",
            "incoterms",
            "eta_requested",
            "remarks",
            "status",
        )


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportDetailResource                                ║
# ║  Type: ModelResource                                         ║
# ║  Purpose: Import & Export for POExportDetail                 ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportDetailResource(resources.ModelResource):
    header = fields.Field(
        column_name="header",
        attribute="header",
        widget=ForeignKeyWidget(POExportHeader, "po_no"),
    )
    distributoritem = fields.Field(
        column_name="distributoritem",
        attribute="distributoritem",
        widget=ForeignKeyWidget(DistributorItem, "code"),
    )
    currency = fields.Field(
        column_name="currency",
        attribute="currency",
        widget=ForeignKeyWidget(Currency, "code"),
    )

    class Meta:
        model = POExportDetail
        import_id_fields = ["header", "distributoritem"]
        fields = (
            "header",
            "distributoritem",
            "item_description",
            "qty",
            "unit_price",
            "total",
            "currency",
            "remarks",
            "status",
        )


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportDetailInline                                  ║
# ║  Type: TabularInline                                         ║
# ║  Purpose: Inline editing of POExportDetail inside Header     ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportDetailInline(admin.TabularInline):
    model = POExportDetail
    extra = 1
    autocomplete_fields = ("distributoritem", "currency")
    fields = (
        "distributoritem",
        "item_description",
        "qty",
        "unit_price",
        "total",
        "currency",
        "remarks",
        "status",
    )
    readonly_fields = ("total",)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportHeaderAdmin                                   ║
# ║  Type: ModelAdmin                                            ║
# ║  Purpose: Admin Site Configuration for PO Export Header      ║
# ╟──────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/admin/purchase_order_admin.py        ║
# ║  Created: Sep/25-2026 by Faisal S                            ║
# ╚══════════════════════════════════════════════════════════════╝
@admin.register(POExportHeader)
class POExportHeaderAdmin(MassActionMixin, BaseModelAdmin, ImportExportModelAdmin):
    resource_class = POExportHeaderResource
    import_formats = [CSV, XLSX]
    export_formats = [CSV, XLSX]
    change_list_template = "admin/supplychain/poexportheader/change_list.html"
    import_export_change_list_template = "admin/supplychain/poexportheader/change_list.html"
    list_per_page = 50
    inlines = [POExportDetailInline]

    list_display = (
        BaseModelAdmin.list_display_id
        + ("po_no_badge", "po_id", "country")
        + ("purchase_date", "items_count_display", "total_qty_display", "total_amount_display", "currency_badge", "incoterms_badge")
        + ("coo_no", "coo_date", "eta_requested")
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("id", "po_no_badge")
    search_fields = BaseModelAdmin.search_fields + (
        "po_no",
        "po_id",
        "coo_no",
        "country__name",
        "remarks",
    )
    list_filter = BaseModelAdmin.list_filter + (
        "incoterms",
        "currency",
        "country",
        ("purchase_date", admin.DateFieldListFilter),
        ("eta_requested", admin.DateFieldListFilter),
    )
    ordering = ("-purchase_date", "-id")
    autocomplete_fields = ("country", "currency")

    fields = None
    fieldsets = (
        (
            _("PO Header & Identification"),
            {
                "fields": (
                    ("po_no", "po_id"),
                    ("purchase_date", "country"),
                    ("incoterms", "eta_requested"),
                    "currency",
                )
            },
        ),
        (
            _("Certificate of Origin (COO) Details"),
            {
                "classes": ("collapse",),
                "fields": (
                    ("coo_no", "coo_date"),
                ),
            },
        ),
        (
            _("Remarks & System Info"),
            {
                "classes": ("collapsed",),
                "fields": (
                    "remarks",
                    "status",
                    "remark",
                    "slug",
                ),
                "description": "System related information.",
            },
        ),
    )

    @admin.display(description=_("PO Number"), ordering="po_no")
    def po_no_badge(self, obj):
        if not obj.po_no:
            return "-"
        return format_html(
            '<span style="font-weight: 700; color: #0d47a1; font-family: monospace;">{}</span>',
            obj.po_no,
        )

    @admin.display(description=_("Currency"), ordering="currency__code")
    def currency_badge(self, obj):
        if not obj.currency:
            return "-"
        return format_html(
            '<span style="font-weight: 600; background-color: #e3f2fd; color: #0d47a1; padding: 2px 6px; border-radius: 4px;">{}</span>',
            obj.currency.code,
        )

    @admin.display(description=_("Incoterms"), ordering="incoterms")
    def incoterms_badge(self, obj):
        if not obj.incoterms:
            return "-"
        return format_html(
            '<span style="font-weight: 600; background-color: #fff3e0; color: #e65100; padding: 2px 6px; border-radius: 4px;">{}</span>',
            obj.incoterms,
        )

    @admin.display(description=_("Items"), ordering=None)
    def items_count_display(self, obj):
        count = obj.items_count
        return format_html('<span class="badge badge-info" style="font-size: 0.9em;">{} items</span>', count)

    @admin.display(description=_("Total Qty"), ordering=None)
    def total_qty_display(self, obj):
        qty = obj.total_qty
        return f"{qty:,.2f}".rstrip("0").rstrip(".")

    @admin.display(description=_("Total Amount"), ordering=None)
    def total_amount_display(self, obj):
        total = obj.total_amount
        sym = obj.currency.symbol if obj.currency and obj.currency.symbol else ""
        formatted_total = f"{total:,.2f}" if total is not None else "0.00"
        return format_html(
            '<strong style="color: #2e7d32;">{} {}</strong>',
            sym,
            formatted_total,
        )


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportDetailAdmin                                   ║
# ║  Type: ModelAdmin                                            ║
# ║  Purpose: Admin Site Configuration for PO Export Detail      ║
# ╚══════════════════════════════════════════════════════════════╝
@admin.register(POExportDetail)
class POExportDetailAdmin(MassActionMixin, BaseModelAdmin, ImportExportModelAdmin):
    resource_class = POExportDetailResource
    import_formats = [CSV, XLSX]
    export_formats = [CSV, XLSX]
    list_per_page = 50

    list_display = (
        BaseModelAdmin.list_display_id
        + ("header_badge", "distributoritem", "item_description", "qty_display", "unit_price_display", "total_display", "currency_badge")
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("id", "header_badge")
    search_fields = BaseModelAdmin.search_fields + (
        "header__po_no",
        "distributoritem__name",
        "distributoritem__code",
        "item_description",
        "remarks",
    )
    list_filter = BaseModelAdmin.list_filter + (
        "currency",
        "distributoritem",
    )
    ordering = ("-id",)
    autocomplete_fields = ("header", "distributoritem", "currency")
    readonly_fields = BaseModelAdmin.readonly_fields + ("total",)

    @admin.display(description=_("PO Header"), ordering="header__po_no")
    def header_badge(self, obj):
        if not obj.header or not obj.header.po_no:
            return "-"
        return format_html(
            '<span style="font-weight: 700; color: #0d47a1; font-family: monospace;">{}</span>',
            obj.header.po_no,
        )

    @admin.display(description=_("Qty"), ordering="qty")
    def qty_display(self, obj):
        if obj.qty is None:
            return "-"
        return f"{obj.qty:,.2f}".rstrip("0").rstrip(".")

    @admin.display(description=_("Unit Price"), ordering="unit_price")
    def unit_price_display(self, obj):
        if obj.unit_price is None:
            return "-"
        sym = obj.currency.symbol if obj.currency and obj.currency.symbol else ""
        return f"{sym} {obj.unit_price:,.2f}"

    @admin.display(description=_("Total"), ordering="total")
    def total_display(self, obj):
        if obj.total is None:
            return "-"
        sym = obj.currency.symbol if obj.currency and obj.currency.symbol else ""
        formatted_total = f"{obj.total:,.2f}"
        return format_html(
            '<strong style="color: #2e7d32;">{} {}</strong>',
            sym,
            formatted_total,
        )

    @admin.display(description=_("Currency"), ordering="currency__code")
    def currency_badge(self, obj):
        if not obj.currency:
            return "-"
        return format_html(
            '<span style="font-weight: 600; background-color: #e3f2fd; color: #0d47a1; padding: 2px 6px; border-radius: 4px;">{}</span>',
            obj.currency.code,
        )


# Backward compatibility aliases
PurchaseOrderAdmin = POExportHeaderAdmin
PurchaseOrderImportRsc = POExportHeaderResource
