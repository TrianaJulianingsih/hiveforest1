from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Coalesce
from apps.base.models.abstract_models import GenericAbstract
from apps.regulatory.mixins import RegulatoryLogMixin
from apps.regulatory.models.product_models import refresh_product_names


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductMaster                                       ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: One RA line: product, pack size, strength, maker ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\product_master_models.py     ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class ProductMaster(RegulatoryLogMixin, GenericAbstract):
    product = models.ForeignKey("Product", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="product_masters", verbose_name="Product")
    pack_size = models.ForeignKey("PackSize", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="product_masters", verbose_name="Pack Size")
    strength = models.ForeignKey("Strength", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="product_masters", verbose_name="Strength (Generic)")
    drug_product_manufacturer = models.ForeignKey("ProductManufacturer", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="product_masters", verbose_name="Drug Product Manufacturer")
    # Set by the form from License No. + the product's country; rows with the same license share it
    registration = models.ForeignKey("Registration", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="product_masters", verbose_name="Registration")
    storage_condition = models.ForeignKey("StorageCondition", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="product_masters", verbose_name="Storage condition")
    shelf_life = models.ForeignKey("ShelfLife", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="product_masters", verbose_name="Shelf Life")
    initial_approval_date = models.DateField(null=True, blank=True, verbose_name="Initial Approval Date")
    current_approval_date = models.DateField(null=True, blank=True, verbose_name="Current Approval Date")
    license_validity = models.DateField(null=True, blank=True, verbose_name="License Validity")

    class Meta:
        verbose_name = "Product Master"
        verbose_name_plural = "Product Master"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # RA key; a row without a strength or a maker counts as 0
            models.UniqueConstraint(
                "product",
                "pack_size",
                Coalesce("strength", models.Value(0), output_field=models.BigIntegerField()),
                Coalesce("drug_product_manufacturer", models.Value(0), output_field=models.BigIntegerField()),
                condition=models.Q(deleted=False),
                name="ra_productmaster_key_active_uniq",
            ),
        ]

    def clean(self):
        super().clean()
        # The admin form skips the conditional constraint above, so the RA key is checked here
        if not (self.product_id and self.pack_size_id):
            return
        rows = type(self).objects.filter(
            deleted=False,
            product_id=self.product_id,
            pack_size_id=self.pack_size_id,
            strength_id=self.strength_id or None,
            drug_product_manufacturer_id=self.drug_product_manufacturer_id or None,
        ).exclude(pk=self.pk)
        if rows.exists():
            raise ValidationError("This product, pack size, strength and manufacturer are already in Product Master.")

    def _label(self):
        # RA reads a row as brand - strength - pack size - Product ID (when SCM has one)
        product = self.product if self.product_id else None
        brand = product.product_name.name if product is not None and product.product_name_id else ""
        code = (product.product_id or "") if product is not None else ""
        strength = self.strength.name if self.strength_id else ""
        pack_size = self.pack_size.name if self.pack_size_id else ""
        return " - ".join(part for part in (brand, strength, pack_size, code) if part)

    def save(self, *args, **kwargs):
        self.name = self._label()[:100]
        super().save(*args, **kwargs)
        # Product unique names are built from these rows
        refresh_product_names()

    def __str__(self):
        return self._label()

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductMasterDrugSubstance                          ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: Drug substances checked on a Product Master row  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\product_master_models.py     ║
# ║  Created: Oct/04-2026 by Akram                             ║
# ║  Updates: ?                                                ║
# ╚════════════════════════════════════════════════════════════╝
class ProductMasterDrugSubstance(RegulatoryLogMixin, GenericAbstract):
    product_master = models.ForeignKey("ProductMaster", on_delete=models.CASCADE, default="", null=True, blank=False, related_name="drug_substance_links", verbose_name="Product Master")
    drug_substance = models.ForeignKey("DrugSubstance", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="product_master_links", verbose_name="Drug Substance")

    class Meta:
        verbose_name = "Product Master Drug Substance"
        verbose_name_plural = "Product Master Drug Substances"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # One active row per pair, soft deleted rows do not block a re-add
            models.UniqueConstraint(fields=["product_master", "drug_substance"], condition=models.Q(deleted=False), name="ra_productmaster_substance_active_uniq"),
        ]

    def save(self, *args, **kwargs):
        self.name = (self.drug_substance.name if self.drug_substance_id else "")[:100]
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product_master} | {self.drug_substance}"