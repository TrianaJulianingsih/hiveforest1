from collections import Counter

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.base.models.abstract_models import GenericAbstract
from apps.regulatory.mixins import RegulatoryLogMixin


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Product                                             ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: What RA registers, by RA Code and Product ID     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\product_models.py            ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class Product(RegulatoryLogMixin, GenericAbstract):
    # Filled by refresh_product_names(); RA may edit it until the data behind it changes
    name = models.CharField(max_length=255, null=False, blank=True, default="", verbose_name="Unique Name")
    # Last name built by refresh_product_names(), tells a manual edit apart from a data change
    auto_name = models.CharField(max_length=255, null=False, blank=True, default="", editable=False, verbose_name="Last Automatic Name")
    # Filled by generate_ra_code() once RA decides the formula
    ra_code = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="RA Code")
    # Copied from the SCM item, never typed; empty while SCM has no item yet
    product_id = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Product ID")
    # SCM only has products on the market, so the status decides when an SCM item can be chosen
    commercial_status = models.ForeignKey("CommercialStatus", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="products", verbose_name="Commercial Status")
    # SET_NULL so a QAD sync delete in SCM never removes RA data
    manufacturing_item = models.ForeignKey("supplychain.ManufacturingItem", on_delete=models.SET_NULL, default="", null=True, blank=True, related_name="ra_products", verbose_name="Manufacturing Item")
    # RA brand list of its own, not linked to Sales
    product_name = models.ForeignKey("ProductBrand", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="products", verbose_name="Product Brand")
    # Product ID is made per country, so RA picks the country before the SCM item
    country = models.ForeignKey("base.Country", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="ra_products", verbose_name="Country")
    business = models.ForeignKey("humancapital.Business", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="ra_products", verbose_name="Product Group")
    product_type = models.ForeignKey("ProductType", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="products", verbose_name="Product Type")
    dosage_form = models.ForeignKey("DosageForm", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="products", verbose_name="Dosage Forms / Device Type")
    route_of_administration = models.ForeignKey("RouteOfAdministration", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="products", verbose_name="Route of Administration")

    # Sales has a model named Product too, these two relations need their own names
    uby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_updated",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Updated by"
    )
    dby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_deleted",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Deleted by"
    )

    class Meta:
        verbose_name = "Product"
        verbose_name_plural = "Products"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # One active product per SCM item; products not in SCM yet have none
            models.UniqueConstraint(fields=["manufacturing_item"], condition=models.Q(deleted=False), name="ra_product_item_active_uniq"),
        ]

    # RA code formula is not decided yet, put it here when it is
    def generate_ra_code(self):
        return self.ra_code

    def clean(self):
        super().clean()
        name = (self.name or "").strip()
        if name and type(self).objects.filter(deleted=False, name__iexact=name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": "Another product already uses this name."})
        # The admin form skips the conditional constraint above, so it is checked here
        if self.manufacturing_item_id and type(self).objects.filter(deleted=False, manufacturing_item_id=self.manufacturing_item_id).exclude(pk=self.pk).exists():
            raise ValidationError({"manufacturing_item": "Another product already uses this SCM item."})
        stored = None if self._state.adding else type(self).objects.filter(pk=self.pk).values_list("manufacturing_item_id", flat=True).first()
        if not self.manufacturing_item_id or self.manufacturing_item_id == stored:
            return
        # A product taken off the market keeps its SCM item as history, only a new link is checked
        if not (self.commercial_status_id and self.commercial_status.uses_scm_item):
            raise ValidationError({"manufacturing_item": "Choose the SCM item while the Commercial Status uses one (e.g. Marketed)."})

    def save(self, *args, **kwargs):
        # Product ID belongs to SCM, so it always follows the chosen item
        self.product_id = self.manufacturing_item.code if self.manufacturing_item_id else ""
        stored = {} if self._state.adding else type(self).objects.filter(pk=self.pk).values("name", "country_id").first() or {}
        # A name typed in this save wins over the formula, even when the data changed in the same save
        typed = bool(self.name) and self.name != stored.get("name")
        if not self.name:
            # An empty name means: use the automatic one
            self.name = self.auto_name or (self.product_name.name if self.product_name_id else "")
        self.ra_code = self.generate_ra_code()
        super().save(*args, **kwargs)
        old_country = stored.get("country_id")
        if old_country and self.country_id and old_country != self.country_id:
            move_registrations(self)
        refresh_product_names(keep=self.pk if typed else None)
        # Row titles show the brand and Product ID of this product
        from apps.regulatory.models.lookup_models import refresh_row_titles
        refresh_row_titles(product=self)

    def __str__(self):
        return self.name

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: refresh_product_names                               ║
# ║  Type: Function                                            ║
# ║  Purpose: Rebuild the automatic name of every Product      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\product_models.py            ║
# ║  Created: Oct/03-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
def refresh_product_names(keep=None):
    # Brand - Dosage Form - Route - Strength of its rows - Country - Product ID
    rows = Product.objects.filter(deleted=False).values_list(
        "pk", "name", "auto_name", "product_name__name", "dosage_form__name", "route_of_administration__name",
        "product_id", "country__name", "product_masters__deleted", "product_masters__strength__name",
    )
    current, details = {}, {}
    for pk, name, auto_name, brand, form, route, code, country, row_deleted, strength in rows:
        current[pk] = (name, auto_name)
        values = details.setdefault(pk, ([brand, form, route], set(), country or "", code))
        if row_deleted is False:
            values[1].add(strength or "")

    def joined(items, separator):
        return separator.join(sorted(item for item in items if item))

    automatic = {
        pk: " - ".join(part for part in (*base, joined(strengths, " / "), country, code) if part)
        for pk, (base, strengths, country, code) in details.items()
    }
    # Identical data: the id keeps the name unique until RA fills in what tells them apart
    used = Counter(name.lower() for name in automatic.values())
    automatic = {pk: (f"{name} - #{pk}" if used[name.lower()] > 1 else name)[:255] for pk, name in automatic.items()}
    # A manual edit stays until the data behind the name changes
    final = {pk: current[pk][0] if automatic[pk] == current[pk][1] or pk == keep else automatic[pk] for pk in automatic}
    used = Counter(name.lower() for name in final.values())
    changed = []
    for pk, name in final.items():
        if used[name.lower()] > 1 and name == automatic[pk]:
            name = f"{name} - #{pk}"[:255]
        if (name, automatic[pk]) != current[pk]:
            changed.append(Product(pk=pk, name=name, auto_name=automatic[pk]))
    Product.objects.bulk_update(changed, ["name", "auto_name"])

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: move_registrations                                  ║
# ║  Type: Function                                            ║
# ║  Purpose: Rows move to the license of the new country      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\product_models.py            ║
# ║  Created: Oct/08-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
def move_registrations(product):
    # A license belongs to one country; rows of a product whose country was corrected go to the license there
    from apps.regulatory.models.registration_models import Registration
    for row in product.product_masters.filter(registration__isnull=False).select_related("registration"):
        old = row.registration
        if old.country_id == product.country_id:
            continue
        target = Registration.objects.filter(deleted=False, license_no__iexact=old.license_no, country_id=product.country_id).first()
        shared = old.product_masters.filter(deleted=False).exclude(product=product).exists()
        if target is None and not shared:
            # Only this product uses the license, so the license itself moves
            Registration.objects.filter(pk=old.pk).update(country_id=product.country_id)
            continue
        if target is None:
            target = Registration(license_no=old.license_no, country_id=product.country_id, ma_holder_id=old.ma_holder_id, regulatory_status_id=old.regulatory_status_id, approved_indication=old.approved_indication)
            target.save()
        type(row).objects.filter(pk=row.pk).update(registration=target)

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: refresh_country_names                               ║
# ║  Type: Signal receiver                                     ║
# ║  Purpose: Product names follow a base Country rename       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\product_models.py            ║
# ║  Created: Oct/07-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@receiver(post_save, sender="base.Country")
def refresh_country_names(sender, instance, raw=False, **kwargs):
    # base.Country belongs to another module, so RA listens to it instead of changing it
    if not raw and instance.ra_products.filter(deleted=False).exists():
        refresh_product_names()