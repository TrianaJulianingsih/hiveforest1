from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.base.models.abstract_models import GenericAbstract
from apps.regulatory.mixins import RegulatoryLogMixin


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: MAHolder                                            ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: Companies acting as MA Holder, picked from base  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\company_models.py            ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class MAHolder(RegulatoryLogMixin, GenericAbstract):
    company = models.ForeignKey("base.Company", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="ra_ma_holders", verbose_name="Company")

    class Meta:
        verbose_name = "MA Holder"
        verbose_name_plural = "MA Holders"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # One active row per company, soft deleted rows do not block a re-add
            models.UniqueConstraint(fields=["company"], condition=models.Q(deleted=False), name="ra_maholder_company_active_uniq"),
        ]

    def clean(self):
        super().clean()
        # The admin form skips the conditional constraint above, so it is checked here
        if self.company_id and type(self).objects.filter(deleted=False, company_id=self.company_id).exclude(pk=self.pk).exists():
            raise ValidationError({"company": "This company is already an MA holder."})

    def save(self, *args, **kwargs):
        if self.company_id:
            self.name = self.company.name
        super().save(*args, **kwargs)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ManufacturingSite                                   ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: Production site or line; RA picks it by name     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\company_models.py            ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/06-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class ManufacturingSite(RegulatoryLogMixin, GenericAbstract):
    initial = models.CharField(max_length=12, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=30, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Manufacturing Site"
        verbose_name_plural = "Manufacturing Sites"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    # RA treats the site as the unique key, so it is never empty and never repeated
    def clean(self):
        super().clean()
        name = (self.name or "").strip()
        if not name:
            raise ValidationError({"name": "Site name is required."})
        taken = type(self).objects.filter(name__iexact=name, deleted=False).exclude(pk=self.pk)
        if taken.exists():
            raise ValidationError({"name": "This site name is already used."})

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Names built from the site text follow a rename
        for maker in self.product_manufacturers.filter(deleted=False).select_related("company"):
            maker.save()
        for supplier in self.suppliers.filter(deleted=False).select_related("company"):
            supplier.save()

    def __str__(self):
        return self.name or ""


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductManufacturer                                 ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: Drug product maker, a company with optional site ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\company_models.py            ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class ProductManufacturer(RegulatoryLogMixin, GenericAbstract):
    company = models.ForeignKey("base.Company", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="ra_product_manufacturers", verbose_name="Company")
    # Empty when RA lists the company without a site
    site = models.ForeignKey("ManufacturingSite", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="product_manufacturers", verbose_name="Site")

    class Meta:
        verbose_name = "Drug Product Manufacturer"
        verbose_name_plural = "Drug Product Manufacturers"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # One active row per site; without a site, one per company
            models.UniqueConstraint(fields=["site"], condition=models.Q(deleted=False), name="ra_productmanufacturer_site_active_uniq"),
            models.UniqueConstraint(fields=["company"], condition=models.Q(deleted=False, site__isnull=True), name="ra_productmanufacturer_company_nosite_uniq"),
        ]

    def clean(self):
        super().clean()
        # The admin form skips the conditional constraints above, so they are checked here
        rows = type(self).objects.filter(deleted=False).exclude(pk=self.pk)
        if self.site_id and rows.filter(site_id=self.site_id).exists():
            raise ValidationError({"site": "This site is already a drug product manufacturer."})
        if not self.site_id and self.company_id and rows.filter(company_id=self.company_id, site__isnull=True).exists():
            raise ValidationError({"company": "This company is already a drug product manufacturer without a site."})

    # RA writes this as "Company - Site"; a site named after its company is shown once
    def _label(self):
        company = self.company.name if self.company_id else ""
        site = self.site.name if self.site_id else ""
        return company if site in ("", company) else f"{company} - {site}"

    def save(self, *args, **kwargs):
        self.name = self._label()[:100]
        super().save(*args, **kwargs)

    def __str__(self):
        return self._label()


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: refresh_company_names                               ║
# ║  Type: Signal receiver                                     ║
# ║  Purpose: RA names follow a base Company rename            ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\company_models.py            ║
# ║  Created: Oct/06-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
@receiver(post_save, sender="base.Company")
def refresh_company_names(sender, instance, raw=False, **kwargs):
    # base.Company belongs to another module, so RA listens to it instead of changing it
    if raw:
        return
    for related in (instance.ra_ma_holders, instance.ra_product_manufacturers, instance.ra_suppliers):
        for item in related.filter(deleted=False):
            item.save()