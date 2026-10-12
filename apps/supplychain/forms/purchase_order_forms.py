from decimal import Decimal
from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from apps.base.models.currency_models import Currency
from apps.base.models.location_models import Country
from apps.supplychain.models.distributions_models import DistributorItem
from apps.supplychain.models.purchase_order_models import (
    POExportHeader,
    POExportDetail,
    PurchaseOrderExportHeader,
    PurchaseOrderExportDetail,
)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportHeaderForm                                    ║
# ║  Type: ModelForm                                             ║
# ║  Purpose: Form for creating & updating PO Export Headers     ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportHeaderForm(forms.ModelForm):
    class Meta:
        model = POExportHeader
        fields = [
            "po_no",
            "po_id",
            "country",
            "purchase_date",
            "coo_no",
            "coo_date",
            "currency",
            "incoterms",
            "eta_requested",
            "remarks",
            "status",
        ]
        widgets = {
            "po_no": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Contoh: PO-2026-001"),
                    "required": "required",
                }
            ),
            "po_id": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Contoh: EXT-REF-001"),
                }
            ),
            "country": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;"}),
            "purchase_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "coo_no": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Nomor COO"),
                }
            ),
            "coo_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "currency": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;"}),
            "incoterms": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;"}),
            "eta_requested": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Catatan tambahan untuk Purchase Order ini..."),
                }
            ),
            "status": forms.Select(
                choices=((1, _("Aktif")), (0, _("Non-Aktif"))),
                attrs={"class": "form-control select2", "style": "width: 100%;"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["country"].queryset = Country.objects.filter(
            deleted=False
        ).order_by("name")
        self.fields["currency"].queryset = Currency.objects.filter(
            deleted=False
        ).order_by("code")
        self.fields["status"].widget = forms.Select(
            choices=((1, _("Aktif")), (0, _("Non-Aktif"))),
            attrs={"class": "form-control select2", "style": "width: 100%;"},
        )

        # Set default currency on new form
        if not self.instance.pk and "currency" in self.fields:
            default_curr = Currency.objects.filter(
                is_default=True, deleted=False
            ).first()
            if default_curr:
                self.fields["currency"].initial = default_curr.pk


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportDetailForm                                    ║
# ║  Type: ModelForm                                             ║
# ║  Purpose: Form for creating & updating PO Export Details     ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportDetailForm(forms.ModelForm):
    class Meta:
        model = POExportDetail
        fields = [
            "distributoritem",
            "item_description",
            "qty",
            "unit_price",
            "total",
            "currency",
            "remarks",
        ]
        widgets = {
            "distributoritem": forms.Select(
                attrs={"class": "form-control select2 detail-item-select", "style": "width: 100%;", "required": "required"}
            ),
            "item_description": forms.TextInput(
                attrs={"class": "form-control detail-item-desc", "placeholder": _("Deskripsi item")}
            ),
            "qty": forms.NumberInput(
                attrs={
                    "class": "form-control detail-qty text-right",
                    "step": "0.01",
                    "min": "0",
                    "placeholder": "0.00",
                    "required": "required",
                }
            ),
            "unit_price": forms.NumberInput(
                attrs={
                    "class": "form-control detail-unit-price text-right",
                    "step": "0.0001",
                    "min": "0",
                    "placeholder": "0.0000",
                    "required": "required",
                }
            ),
            "total": forms.NumberInput(
                attrs={
                    "class": "form-control bg-light detail-total text-right font-weight-bold text-success",
                    "step": "0.0001",
                    "placeholder": "0.0000",
                    "readonly": "readonly",
                }
            ),
            "currency": forms.Select(attrs={"class": "form-control select2 detail-currency", "style": "width: 100%;"}),
            "remarks": forms.TextInput(
                attrs={"class": "form-control detail-remarks", "placeholder": _("Catatan item")}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["distributoritem"].queryset = (
            DistributorItem.objects.filter(deleted=False)
            .select_related("group", "distributor")
            .order_by("name")
        )
        self.fields["currency"].queryset = Currency.objects.filter(
            deleted=False
        ).order_by("code")

    def clean_qty(self):
        qty = self.cleaned_data.get("qty")
        if qty is not None and qty < 0:
            raise forms.ValidationError(_("Quantity tidak boleh bernilai negatif."))
        return qty

    def clean_unit_price(self):
        unit_price = self.cleaned_data.get("unit_price")
        if unit_price is not None and unit_price < 0:
            raise forms.ValidationError(
                _("Unit price tidak boleh bernilai negatif.")
            )
        return unit_price

    def clean(self):
        cleaned_data = super().clean()
        qty = cleaned_data.get("qty")
        unit_price = cleaned_data.get("unit_price")
        if qty is not None and unit_price is not None:
            cleaned_data["total"] = Decimal(str(qty)) * Decimal(str(unit_price))
        return cleaned_data


# Inline Formset for PO Export Details under PO Export Header
POExportDetailFormSet = inlineformset_factory(
    POExportHeader,
    POExportDetail,
    form=POExportDetailForm,
    extra=1,
    can_delete=True,
)

# Compatibility Alias
PurchaseOrderForm = POExportHeaderForm
