from decimal import Decimal
from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from apps.base.models.currency_models import Currency
from apps.base.models.location_models import Country
from apps.supplychain.models.distributions_models import DistributorItem
from apps.supplychain.models.customer_models import Customer
from apps.supplychain.models.incoterm_models import Incoterm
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
            "customer",
            "purchase_date",
            "coo_no",
            "coo_date",
            "currency",
            "incoterm",
            "eta_requested",
            "remarks",
            "status",
        ]
        widgets = {
            "po_no": forms.TextInput(
                attrs={
                    "class": "form-control bg-light font-weight-bold",
                    "placeholder": _("Auto (e.g. 2026-009-AL)"),
                    "readonly": "readonly",
                }
            ),
            "po_id": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Contoh: EXT-REF-001"),
                }
            ),
            "country": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;", "required": "required"}),
            "customer": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;"}),
            "purchase_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "coo_no": forms.TextInput(
                attrs={
                    "class": "form-control bg-light font-weight-bold",
                    "placeholder": _("Auto (e.g. 009)"),
                    "readonly": "readonly",
                }
            ),
            "coo_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "currency": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;"}),
            "incoterm": forms.Select(attrs={"class": "form-control select2", "style": "width: 100%;"}),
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
        self.fields["po_no"].required = False
        self.fields["coo_no"].required = False

        if "customer" in self.fields:
            self.fields["customer"].queryset = Customer.objects.filter(
                deleted=False
            ).order_by("name")
        self.fields["country"].queryset = Country.objects.filter(
            deleted=False
        ).order_by("name")
        self.fields["currency"].queryset = Currency.objects.filter(
            deleted=False
        ).order_by("code")
        if "incoterm" in self.fields:
            self.fields["incoterm"].queryset = Incoterm.objects.filter(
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
            ).first() or Currency.objects.filter(code="USD", deleted=False).first()
            if default_curr:
                self.fields["currency"].initial = default_curr.pk

    def clean(self):
        cleaned_data = super().clean()
        country = cleaned_data.get("country")
        purchase_date = cleaned_data.get("purchase_date")
        po_no = cleaned_data.get("po_no")
        coo_no = cleaned_data.get("coo_no")

        if country and (not po_no or not coo_no):
            auto_coo, auto_po = POExportHeader.generate_next_numbers(
                country=country,
                purchase_date=purchase_date,
                exclude_pk=self.instance.pk,
            )
            if not coo_no:
                cleaned_data["coo_no"] = auto_coo
            if not po_no:
                cleaned_data["po_no"] = auto_po

        incoterm = cleaned_data.get("incoterm")
        if incoterm:
            cleaned_data["incoterms"] = incoterm.code

        return cleaned_data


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
        self.fields["total"].required = False
        self.fields["currency"].required = False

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
    extra=0,
    can_delete=True,
)

# Compatibility Alias
PurchaseOrderForm = POExportHeaderForm
