from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from apps.base.models.abstract_models import GenericAbstract
from apps.regulatory.mixins import RegulatoryLogMixin


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Registration                                        ║
# ║  Type: Concrete model                                      ║
# ║  Purpose: One marketing authorization (one License No.)    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\models\registration_models.py       ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class Registration(RegulatoryLogMixin, GenericAbstract):
    license_no = models.CharField(max_length=255, null=True, blank=True, default="", verbose_name="License No.")
    regulatory_status = models.ForeignKey("RegulatoryStatus", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="registrations", verbose_name="Regulatory Status")
    approved_indication = models.TextField(null=True, blank=True, default="", verbose_name="Approved Indication")
    country = models.ForeignKey("base.Country", on_delete=models.PROTECT, default="", null=True, blank=False, related_name="ra_registrations", verbose_name="Country")
    ma_holder = models.ForeignKey("MAHolder", on_delete=models.PROTECT, default="", null=True, blank=True, related_name="registrations", verbose_name="MA Holder")

    class Meta:
        verbose_name = "Registration"
        verbose_name_plural = "Registrations"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
        constraints = [
            # One active license per License No. + Country, letter case ignored; Product Master rows share it
            models.UniqueConstraint(Lower("license_no"), "country", condition=models.Q(deleted=False) & ~models.Q(license_no=""), name="ra_registration_license_country_active_uniq"),
        ]

    def clean(self):
        super().clean()
        # The admin form skips the conditional constraint above, so it is checked here
        license_no = (self.license_no or "").strip()
        if license_no and self.country_id:
            taken = type(self).objects.filter(deleted=False, license_no__iexact=license_no, country_id=self.country_id).exclude(pk=self.pk)
            if taken.exists():
                raise ValidationError({"license_no": "This License No. is already used in this country."})

    def save(self, *args, **kwargs):
        # Typed by RA; outer spaces would split one license into two
        self.license_no = (self.license_no or "").strip()
        # A license has no name of its own, the license number is used instead
        self.name = (self.license_no or self.name or "")[:100]
        super().save(*args, **kwargs)

    def __str__(self):
        return " - ".join(part for part in (self.license_no, str(self.country) if self.country_id else "") if part)