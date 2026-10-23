# ============================================================
#  Name: Incoterm
#  Type: Model
#  Purpose: Master Incoterms Model for Supply Chain Export
# ╟╢
#  Path: apps/supplychain/models/incoterm_models.py
#  Created: Oct/19-2026 by Faisal S
#  Updates: Oct/19-2026 - Master Incoterm CRUD standard
# ============================================================

from django.conf import settings
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.base.mixins import SystemLogModelMixin
from apps.base.models.abstract_models import GenericAbstract


class Incoterms(models.TextChoices):
    FOB = "FOB", "FOB - Free on Board"
    CIF = "CIF", "CIF - Cost, Insurance, and Freight"
    EXW = "EXW", "EXW - Ex Works"
    FCA = "FCA", "FCA - Free Carrier"
    CPT = "CPT", "CPT - Carriage Paid To"
    CIP = "CIP", "CIP - Carriage and Insurance Paid to"
    DAP = "DAP", "DAP - Delivered at Place"
    DPU = "DPU", "DPU - Delivered at Place Unloaded"
    DDP = "DDP", "DDP - Delivered Duty Paid"
    CFR = "CFR", "CFR - Cost and Freight"
    FAS = "FAS", "FAS - Free Alongside Ship"


class Incoterm(SystemLogModelMixin, GenericAbstract):
    cby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="supplychain_incoterm_created",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        verbose_name="Created by",
    )
    uby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="supplychain_incoterm_updated",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Updated by",
    )
    dby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="supplychain_incoterm_deleted",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Deleted by",
    )
    code = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        verbose_name=_("Incoterm Code"),
        help_text=_("3-letter Incoterm code (e.g. FOB, CIF, EXW)"),
    )

    class Meta:
        db_table = "supplychain_incoterm"
        verbose_name = _("Incoterm")
        verbose_name_plural = _("Incoterms")
        ordering = ["code"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        if self.name and self.name != self.code:
            return f"{self.code} - {self.name}"
        return self.code

    def clean(self):
        if self.code:
            self.code = self.code.strip().upper()
        if not self.name and self.code:
            # Match standard name if available
            dict_names = dict(Incoterms.choices)
            self.name = dict_names.get(self.code, self.code)
        if not self.slug and self.code:
            base_slug = slugify(self.code)
            slug = base_slug
            counter = 1
            qs = Incoterm.objects.all()
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            while qs.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().clean()
