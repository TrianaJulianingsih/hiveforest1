from decimal import Decimal
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract


class Currency(GenericAbstract):
    code = models.CharField(
        max_length=10,
        unique=True,
        db_index=True,
        verbose_name=_("Code"),
        help_text=_("Standard ISO 4217 Currency Code (e.g. IDR, USD, EUR, JPY)"),
    )
    symbol = models.CharField(
        max_length=20,
        default="",
        verbose_name=_("Symbol"),
        help_text=_("Currency Symbol (e.g. Rp, $, €, ¥)"),
    )
    country = models.ForeignKey(
        "base.Country",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="currencies",
        verbose_name=_("Country"),
    )
    country_name = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        verbose_name=_("Country Name"),
    )
    exchange_rate = models.DecimalField(
        max_digits=18,
        decimal_places=6,
        default=Decimal("1.000000"),
        verbose_name=_("Exchange Rate"),
        help_text=_("Exchange rate value relative to standard/base currency"),
    )
    is_default = models.BooleanField(
        default=False,
        verbose_name=_("Is Default Currency"),
        help_text=_("Set as default/base currency in system"),
    )

    class Meta:
        db_table = "base_currency"
        verbose_name = _("Currency")
        verbose_name_plural = _("Currencies")
        ordering = ["code"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        if self.code and self.name:
            return f"{self.code} - {self.name}"
        return self.code or self.name or f"Currency #{self.pk}"

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.upper().strip()
        if self.country and not self.country_name:
            self.country_name = self.country.name
        if self.is_default:
            Currency.objects.filter(is_default=True).exclude(pk=self.pk).update(
                is_default=False
            )
        super().save(*args, **kwargs)
