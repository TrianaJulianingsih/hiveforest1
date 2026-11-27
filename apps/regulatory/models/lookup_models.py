from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from apps.base.models.abstract_models import GenericAbstract
from apps.regulatory.mixins import RegulatoryLogMixin
from apps.regulatory.models.product_models import refresh_product_names


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductType                                         ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA lookup list for Product Type                  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class ProductType(RegulatoryLogMixin, GenericAbstract):
    # RA lists have no code for these values, so it stays optional
    code = models.CharField(max_length=20, null=False, blank=True, default="", verbose_name="Code")
    initial = models.CharField(max_length=12, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=30, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Product Type"
        verbose_name_plural = "Product Types"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductBrand                                        ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA list of product brands, one row per brand     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/02-2026 by Akram                             ║
# ║  Updates: Oct/09-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class ProductBrand(RegulatoryLogMixin, GenericAbstract):
    # RA lists have no code for these values, so it stays optional
    code = models.CharField(max_length=20, null=False, blank=True, default="", verbose_name="Code")
    initial = models.CharField(max_length=12, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=30, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        # Old table name kept, so the database and the SharePoint views stay as they are
        db_table = "regulatory_productname"
        verbose_name = "Product Brand"
        verbose_name_plural = "Product Brands"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # Each name once, ignoring letter case; soft deleted rows do not block a re-add
            models.UniqueConstraint(Lower("name"), condition=models.Q(deleted=False), name="ra_productname_name_active_uniq", violation_error_message="This product brand already exists."),
        ]

    def clean(self):
        super().clean()
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": "Product brand is required."})
        # The admin form skips the conditional constraint above, so it is checked here
        if type(self).objects.filter(deleted=False, name__iexact=self.name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": "This product brand already exists."})

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Product unique names start with this brand
        refresh_product_names()

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: DosageForm                                          ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA lookup list for Dosage Forms / Device Type    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class DosageForm(RegulatoryLogMixin, GenericAbstract):
    # RA lists have no code for these values, so it stays optional
    code = models.CharField(max_length=20, null=False, blank=True, default="", verbose_name="Code")
    initial = models.CharField(max_length=12, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=30, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Dosage Form / Device Type"
        verbose_name_plural = "Dosage Forms / Device Types"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # The dosage form is part of the product unique names
        refresh_product_names()

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RouteOfAdministration                               ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA lookup list for Route of Administration       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class RouteOfAdministration(RegulatoryLogMixin, GenericAbstract):
    # RA lists have no code for these values, so it stays optional
    code = models.CharField(max_length=20, null=False, blank=True, default="", verbose_name="Code")
    initial = models.CharField(max_length=12, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=30, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Route of Administration"
        verbose_name_plural = "Routes of Administration"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # The route is part of the product unique names
        refresh_product_names()

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Substance                                           ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA lookup list of active substances              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class Substance(RegulatoryLogMixin, GenericAbstract):
    initial = models.CharField(max_length=12, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=30, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Substance"
        verbose_name_plural = "Substances"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    # Without a code the name is what RA picks, so it is never empty and never repeated
    def clean(self):
        super().clean()
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": "Substance name is required."})
        if type(self).objects.filter(name__iexact=self.name, deleted=False).exclude(pk=self.pk).exists():
            raise ValidationError({"name": "This substance name is already used."})

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Drug substance names start with the substance name
        for drug_substance in self.drug_substances.filter(deleted=False).select_related("supplier__company", "supplier__site"):
            drug_substance.save()

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Supplier                                            ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: Drug substance supplier: company, optional site  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class Supplier(RegulatoryLogMixin, GenericAbstract):
    company = models.ForeignKey("base.Company", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="ra_suppliers", verbose_name="Company")
    # Filled when the drug substance comes from one site of the company, e.g. Otsuka Saga
    site = models.ForeignKey("ManufacturingSite", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="suppliers", verbose_name="Site")
    # Where this supplier makes the drug substance; SharePoint shows it in the Drug Substance list
    country = models.ForeignKey("base.Country", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="ra_suppliers", verbose_name="Country")

    class Meta:
        verbose_name = "Supplier"
        verbose_name_plural = "Suppliers"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # One active row per company + site; without a site, one per company
            models.UniqueConstraint(fields=["company", "site"], condition=models.Q(deleted=False), name="ra_supplier_company_site_active_uniq"),
            models.UniqueConstraint(fields=["company"], condition=models.Q(deleted=False, site__isnull=True), name="ra_supplier_company_active_uniq"),
        ]

    def clean(self):
        super().clean()
        # The admin form skips the conditional constraints above, so they are checked here
        rows = type(self).objects.filter(deleted=False, company_id=self.company_id, site_id=self.site_id or None).exclude(pk=self.pk)
        if self.company_id and rows.exists():
            raise ValidationError({"site": "This company and site are already a supplier."})

    # Text used inside the drug substance name; RA writes the company short
    def source_label(self):
        company = self.company if self.company_id else None
        text = (company.shortname or company.name) if company else ""
        site = self.site.name if self.site_id else ""
        return f"{text}, {site}" if site else text

    def save(self, *args, **kwargs):
        if self.company_id:
            site = self.site.name if self.site_id else ""
            self.name = (f"{self.company.name}, {site}" if site else self.company.name)[:100]
        super().save(*args, **kwargs)
        # Drug substance names are built from the supplier
        for drug_substance in self.drug_substances.filter(deleted=False).select_related("substance"):
            drug_substance.save()

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: DrugSubstance                                       ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: One substance from one source, as RA writes it   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class DrugSubstance(RegulatoryLogMixin, GenericAbstract):
    # Generated as "Substance - Company, Site", RA uses this exact text as lookup value
    name = models.CharField(max_length=255, null=False, blank=True, default="", verbose_name="Drug Substance")
    substance = models.ForeignKey("Substance", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="drug_substances", verbose_name="Substance")
    # Our own factories are suppliers too (company + site), so the source is always the supplier
    supplier = models.ForeignKey("Supplier", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="drug_substances", verbose_name="Supplier")
    # Item ID of the SharePoint Drug Substance list, kept for the future sync
    sharepoint_id = models.IntegerField(null=True, blank=True, unique=True, verbose_name="SharePoint ID")

    class Meta:
        verbose_name = "Drug Substance"
        verbose_name_plural = "Drug Substances"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def _source(self):
        return self.supplier.source_label() if self.supplier_id else ""

    def save(self, *args, **kwargs):
        base = self.substance.name if self.substance_id else ""
        source = self._source()
        self.name = f"{base} - {source}" if source else base
        super().save(*args, **kwargs)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: refresh_row_titles                                  ║
# ║  Type: Function                                            ║
# ║  Purpose: Rebuild Product Master row titles after a rename ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/06-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
def refresh_row_titles(**filters):
    from apps.regulatory.models.product_master_models import ProductMaster
    rows = list(ProductMaster.objects.filter(**filters).select_related("product__product_name", "strength", "pack_size"))
    for row in rows:
        row.name = row._label()[:100]
    ProductMaster.objects.bulk_update(rows, ["name"])


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatoryValueAbstract                             ║
# ║  Type: Abstract model                                      ║
# ║  Purpose: One RA pick-list value, unique by its text       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatoryValueAbstract(RegulatoryLogMixin, GenericAbstract):
    # Some RA values are longer than the default 100 characters
    name = models.CharField(max_length=255, null=False, blank=True, default="", verbose_name="Name")

    class Meta:
        abstract = True

    # The value is what RA picks, so it is never empty and never repeated
    def clean(self):
        super().clean()
        self.name = (self.name or "").strip()
        label = self._meta.verbose_name
        if not self.name:
            raise ValidationError({"name": f"{label} is required."})
        if type(self).objects.filter(name__iexact=self.name, deleted=False).exclude(pk=self.pk).exists():
            raise ValidationError({"name": f"This {label.lower()} is already used."})

    def __str__(self):
        return self.name

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Strength                                            ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA pick list of strengths (generic)              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class Strength(RegulatoryValueAbstract):

    class Meta:
        verbose_name = "Strength"
        verbose_name_plural = "Strengths"
        ordering = ("name",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Strength is part of the product unique names and of the row titles
        refresh_product_names()
        refresh_row_titles(strength=self)

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: PackSize                                            ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA pick list of pack sizes                       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class PackSize(RegulatoryValueAbstract):

    class Meta:
        verbose_name = "Pack Size"
        verbose_name_plural = "Pack Sizes"
        ordering = ("name",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # The pack size is part of each Product Master row title
        refresh_row_titles(pack_size=self)

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ShelfLife                                           ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA pick list of shelf lives                      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class ShelfLife(RegulatoryValueAbstract):

    class Meta:
        verbose_name = "Shelf Life"
        verbose_name_plural = "Shelf Lives"
        ordering = ("name",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: StorageCondition                                    ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA pick list of storage conditions               ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class StorageCondition(RegulatoryValueAbstract):

    class Meta:
        verbose_name = "Storage Condition"
        verbose_name_plural = "Storage Conditions"
        ordering = ("name",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: CommercialStatus                                    ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA pick list of commercial statuses              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class CommercialStatus(RegulatoryValueAbstract):
    # Ticked by RA for statuses whose products can be linked to an SCM item, e.g. Marketed
    uses_scm_item = models.BooleanField(default=False, verbose_name="Can Have Product ID", help_text="Products with this status can be linked to a Manufacturing Item (SCM) to get their Product ID.")

    class Meta:
        verbose_name = "Commercial Status"
        verbose_name_plural = "Commercial Statuses"
        ordering = ("name",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatoryStatus                                    ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: RA pick list of license statuses                 ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\lookup_models.py             ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatoryStatus(RegulatoryValueAbstract):

    class Meta:
        verbose_name = "Regulatory Status"
        verbose_name_plural = "Regulatory Statuses"
        ordering = ("name",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]