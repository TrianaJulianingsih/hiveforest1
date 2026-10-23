from django import forms
from django.contrib import admin
from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import register_if_not_registered, MassActionMixin
from apps.regulatory.admin.admin_mixins import RegulatoryChoicesMixin, RegulatorySoftDeleteAdminMixin
from apps.regulatory.models import CommercialStatus, Product, ProductBrand
from apps.supplychain.models import ManufacturingItem


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductAdmin                                        ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Product in Admin Site                ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\product_admin.py              ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/09-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(Product)
class ProductAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("ra_code", "product_id", "country", "commercial_status", "formerly_marketed", "business", "product_type", "dosage_form", "route_of_administration", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_select_related = ("product_name", "country", "commercial_status", "business", "product_type", "dosage_form", "route_of_administration")
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("ra_code", "product_id", "product_name__code", "manufacturing_item__code", "manufacturing_item__name", "country__name")  # Akram | RA - search by manufacturing item
    # Product ID is copied from the chosen SCM item
    readonly_fields = BaseModelAdmin.readonly_fields + ("product_id",)
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "name",
                    "product_name",
                    "country",
                    "ra_code",
                    "commercial_status",
                    "manufacturing_item",
                    "product_id",
                    "business",
                    "product_type",
                    "dosage_form",
                    "route_of_administration",
                    "description",
                    "remark",
                )
            },
        ),
        (
            "System Info",
            {
                "classes": ("collapsed",),
                "fields": ("status", "slug"),
                "description": "System related information.",
            },
        ),
    )

    # 43 item names are shared by several codes, so the code must be visible
    code_label_fields = ("manufacturing_item",)

    @property
    def media(self):
        # jquery.init.js listed first so the script lands after it, where django.jQuery exists
        return super().media + forms.Media(js=("admin/js/jquery.init.js", "custom/js/ra_product_form.js"))

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "product_name":
            kwargs["queryset"] = ProductBrand.objects.filter(deleted=False).order_by("name")
        elif db_field.name == "manufacturing_item":
            kwargs["queryset"] = ManufacturingItem.objects.filter(deleted=False).order_by("code")
        formfield = super().formfield_for_foreignkey(db_field, request, **kwargs)
        if formfield is not None and db_field.name == "commercial_status":
            # ra_product_form.js shows the SCM item only for these statuses
            allowed = CommercialStatus.objects.filter(deleted=False, uses_scm_item=True).values_list("pk", flat=True)
            formfield.widget.attrs["data-scm-statuses"] = ",".join(str(pk) for pk in allowed)
        return formfield

    @admin.display(description="Formerly Marketed", boolean=True)
    def formerly_marketed(self, obj):
        # SCM only has products that were on the market, so its item on a product off the market is history
        status = obj.commercial_status
        return bool(obj.manufacturing_item_id) and status is not None and not status.uses_scm_item