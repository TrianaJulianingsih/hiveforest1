from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import register_if_not_registered, MassActionMixin
from apps.regulatory.admin.admin_mixins import RegulatoryChoicesMixin, RegulatorySoftDeleteAdminMixin
from apps.regulatory.models import MAHolder, ManufacturingSite, ProductManufacturer


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: MAHolderAdmin                                       ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering MA Holder in Admin Site              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\company_admin.py              ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/01-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(MAHolder)
class MAHolderAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("company", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_select_related = ("company",)
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("company__code", "company__name")
    # name follows the chosen company
    readonly_fields = BaseModelAdmin.readonly_fields + ("name",)
    prepopulated_fields = {}
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "company",
                    "name",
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

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ManufacturingSiteAdmin                              ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Manufacturing Site in Admin Site     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\company_admin.py              ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(ManufacturingSite)
class ManufacturingSiteAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("initial", "shortname", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("initial", "shortname")
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "name",
                    "initial",
                    "shortname",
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

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductManufacturerAdmin                            ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Drug Product Manufacturer in Admin   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\company_admin.py              ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(ProductManufacturer)
class ProductManufacturerAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("company", "site", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_select_related = ("company", "site")
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("company__name", "site__name")
    # name is the RA text "Company - Site"
    readonly_fields = BaseModelAdmin.readonly_fields + ("name",)
    prepopulated_fields = {}
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "company",
                    "site",
                    "name",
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

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "site":
            kwargs["queryset"] = ManufacturingSite.objects.filter(deleted=False).order_by("name")
        elif db_field.name == "company":
            kwargs["queryset"] = db_field.remote_field.model.objects.filter(deleted=False).order_by("name")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)