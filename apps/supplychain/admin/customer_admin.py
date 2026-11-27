# ╔════════════════════════════════════════════════════════════╗
# ║  Name: CustomerAdmin                                       ║
# ║  Type: ModelAdmin                                          ║
# ║  Purpose: Django Admin for Supply Chain Master Customer    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/admin/customer_admin.py            ║
# ║  Created: Oct/19-2026 by Faisal S                          ║
# ║  Updates: Oct/19-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝

from django.contrib import admin
from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import MassActionMixin
from apps.supplychain.models.customer_models import Customer


@admin.register(Customer)
class CustomerAdmin(MassActionMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + ("code",)
        + BaseModelAdmin.list_display_name
        + ("company", "country", "city", "phone", "pic_name")
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    search_fields = BaseModelAdmin.search_fields + (
        "code",
        "company__name",
        "company__code",
        "country__name",
        "city",
        "address",
        "pic_name",
        "tax_number",
    )
    list_filter = BaseModelAdmin.list_filter + ("country", "company", "city")
    fields = None
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "code",
                    "name",
                    "company",
                    "country",
                    "status",
                )
            },
        ),
        (
            "Address & Geo Location",
            {
                "fields": (
                    "address",
                    "building",
                    "street",
                    "city",
                    "postal_code",
                    "latitude",
                    "longitude",
                )
            },
        ),
        (
            "Contact & Commercial",
            {
                "fields": (
                    "phone",
                    "email",
                    "pic_name",
                    "pic_phone",
                    "tax_number",
                    "currency",
                    "payment_terms",
                    "description",
                    "remark",
                )
            },
        ),
    )
