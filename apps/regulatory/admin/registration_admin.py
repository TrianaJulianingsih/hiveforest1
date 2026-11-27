from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import register_if_not_registered, MassActionMixin
from apps.regulatory.admin.admin_mixins import RegulatoryChoicesMixin, RegulatorySoftDeleteAdminMixin
from apps.regulatory.models import Registration


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegistrationAdmin                                   ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Registration in Admin Site           ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\registration_admin.py         ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(Registration)
class RegistrationAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    # Not in the RA menu; the Product Master form fills it from License No. + Country
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("license_no", "country", "ma_holder", "regulatory_status", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_select_related = ("country", "ma_holder", "regulatory_status")
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("license_no",)
    # name follows the license number
    readonly_fields = BaseModelAdmin.readonly_fields + ("name",)
    prepopulated_fields = {}
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "license_no",
                    "name",
                    "country",
                    "ma_holder",
                    "regulatory_status",
                    "approved_indication",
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