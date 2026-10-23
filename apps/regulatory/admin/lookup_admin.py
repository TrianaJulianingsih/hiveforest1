from django.db import transaction
from django.urls import reverse
import pandas as pd
from apps.base.admin_base import BaseModelAdmin, PandasImportMixin
from apps.base.admin_utils import register_if_not_registered, MassActionMixin
from apps.regulatory.admin.admin_mixins import RegulatoryChoicesMixin, RegulatorySoftDeleteAdminMixin
from apps.regulatory.models import (
    ProductType,
    ProductBrand,
    DosageForm,
    RouteOfAdministration,
    Substance,
    Supplier,
    DrugSubstance,
    Strength,
    PackSize,
    ShelfLife,
    StorageCondition,
    CommercialStatus,
    RegulatoryStatus,
)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatoryLookupAdmin                               ║
# ║  Type: ModelAdmin base                                     ║
# ║  Purpose: Shared admin for the simple RA lookup lists      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatoryLookupAdmin(PandasImportMixin, RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("code", "initial", "shortname", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("code", "initial", "shortname")
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "code",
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

    # Upload file needs one column named Name
    has_pandas_import = True
    column_mapping = {"NAME": "name"}
    dtype_mapping = {"name": "string"}

    def changelist_view(self, request, extra_context=None):
        opts = self.model._meta
        pandas_import_url = reverse(
            f"admin:{opts.app_label}_{opts.model_name}_pandas_import"
        )
        extra_context = extra_context or {}
        extra_context["has_pandas_import"] = self.has_pandas_import
        extra_context["pandas_import_url"] = pandas_import_url
        return super().changelist_view(request, extra_context=extra_context)

    def process_pandas_data(self, data):
        with transaction.atomic():
            for _, row in data.iterrows():
                value = row["name"]
                if pd.isna(value) or not str(value).strip():
                    continue
                name = str(value).strip()
                # Existing values are skipped so the same file can be uploaded twice
                if self.model.objects.filter(name__iexact=name, deleted=False).exists():
                    continue
                self.model.objects.create(name=name)

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductTypeAdmin                                    ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Product Type in Admin Site           ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(ProductType)
class ProductTypeAdmin(RegulatoryLookupAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductBrandAdmin                                   ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Product Brand in Admin Site          ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/02-2026 by Akram                             ║
# ║  Updates: Oct/09-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(ProductBrand)
class ProductBrandAdmin(RegulatoryLookupAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: DosageFormAdmin                                     ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Dosage Form in Admin Site            ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(DosageForm)
class DosageFormAdmin(RegulatoryLookupAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RouteOfAdministrationAdmin                          ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Route of Administration in Admin     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(RouteOfAdministration)
class RouteOfAdministrationAdmin(RegulatoryLookupAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: SubstanceAdmin                                      ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Substance in Admin Site              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(Substance)
class SubstanceAdmin(RegulatoryLookupAdmin):
    # RA keeps no code for substances
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("initial", "shortname", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    search_fields = BaseModelAdmin.search_fields + ("initial", "shortname")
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
# ║  Name: SupplierAdmin                                       ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Supplier in Admin Site               ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(Supplier)
class SupplierAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("company", "site", "country", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_select_related = ("company", "site", "country")
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("company__code", "company__shortname", "site__name")
    # name follows the chosen company and site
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
                    "country",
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
# ║  Name: DrugSubstanceAdmin                                  ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Drug Substance in Admin Site         ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(DrugSubstance)
class DrugSubstanceAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("substance", "supplier", "sharepoint_id", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    list_select_related = ("substance", "supplier__company", "supplier__site")
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    search_fields = BaseModelAdmin.search_fields + ("substance__name", "supplier__company__name", "supplier__site__name")
    # name is generated from Substance and its source
    readonly_fields = BaseModelAdmin.readonly_fields + ("name",)
    prepopulated_fields = {}
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "name",
                    "substance",
                    "supplier",
                    "sharepoint_id",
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
# ║  Name: RegulatoryValueAdmin                                ║
# ║  Type: ModelAdmin base                                     ║
# ║  Purpose: Shared admin of the six RA pick lists            ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatoryValueAdmin(RegulatoryLookupAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    search_fields = BaseModelAdmin.search_fields
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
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
# ║  Name: StrengthAdmin                                       ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Strength in Admin Site               ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(Strength)
class StrengthAdmin(RegulatoryValueAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: PackSizeAdmin                                       ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Pack Size in Admin Site              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(PackSize)
class PackSizeAdmin(RegulatoryValueAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ShelfLifeAdmin                                      ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Shelf Life in Admin Site             ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(ShelfLife)
class ShelfLifeAdmin(RegulatoryValueAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: StorageConditionAdmin                               ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Storage Condition in Admin Site      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(StorageCondition)
class StorageConditionAdmin(RegulatoryValueAdmin):
    pass

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: CommercialStatusAdmin                               ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Commercial Status in Admin Site      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/07-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(CommercialStatus)
class CommercialStatusAdmin(RegulatoryValueAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + BaseModelAdmin.list_display_name
        + ("uses_scm_item", )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "name",
                    # Ticked statuses show the SCM item on the Product form
                    "uses_scm_item",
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
# ║  Name: RegulatoryStatusAdmin                               ║
# ║  Type: Model                                               ║
# ║  Purpose: Registering Regulatory Status in Admin Site      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\lookup_admin.py               ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(RegulatoryStatus)
class RegulatoryStatusAdmin(RegulatoryValueAdmin):
    pass