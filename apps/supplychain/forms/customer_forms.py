# ============================================================
#  Name: Customer Form
#  Type: Form
#  Purpose: Form definition for Supply Chain Customer Model
# ╟╢
#  Path: apps/supplychain/forms/customer_forms.py
#  Created: Oct/19-2026 by Faisal S
#  Updates: Oct/19-2026 - Initial creation with
#            Select2, validation, and Bootstrap styling       
# ============================================================

from django import forms
from django.utils.translation import gettext_lazy as _
from apps.supplychain.models.customer_models import Customer
from apps.base.models.entity_models import Company
from apps.base.models.location_models import Country
from apps.base.models.currency_models import Currency


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = [
            "code",
            "initial",
            "shortname",
            "name",
            "company",
            "country",
            "currency",
            "payment_terms",
            "tax_number",
            "phone",
            "email",
            "pic_name",
            "pic_phone",
            "address",
            "building",
            "street",
            "city",
            "postal_code",
            "latitude",
            "longitude",
            "status",
        ]
        widgets = {
            "code": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. CUST-EXP-001"),
                }
            ),
            "initial": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. HKOP"),
                }
            ),
            "shortname": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Otsuka Hong Kong"),
                }
            ),
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Otsuka Pharmaceutical (H.K.) Ltd."),
                    "required": "required",
                }
            ),
            "company": forms.Select(
                attrs={
                    "class": "form-control select2",
                    "data-placeholder": _("Select Related Company Entity..."),
                }
            ),
            "country": forms.Select(
                attrs={
                    "class": "form-control select2",
                    "data-placeholder": _("Select Destination / Origin Country..."),
                }
            ),
            "currency": forms.Select(
                attrs={
                    "class": "form-control select2",
                    "data-placeholder": _("Select Default Currency (USD, IDR, etc)..."),
                }
            ),
            "payment_terms": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. TT 30 Days, LC at Sight"),
                }
            ),
            "tax_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Tax ID / NPWP / VAT Number"),
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Office Telephone"),
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("corporate@company.com"),
                }
            ),
            "pic_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Person in Charge (PIC) Name"),
                }
            ),
            "pic_phone": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("PIC Mobile / Direct Phone"),
                }
            ),
            "address": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Full Office or Factory Address"),
                }
            ),
            "building": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Building name, Tower, Floor"),
                }
            ),
            "street": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Street / Road name"),
                }
            ),
            "city": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("City / Regency"),
                }
            ),
            "postal_code": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Postal / ZIP Code"),
                }
            ),
            "latitude": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "any",
                    "placeholder": _("e.g. -6.2088"),
                }
            ),
            "longitude": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "any",
                    "placeholder": _("e.g. 106.8456"),
                }
            ),
            "status": forms.Select(
                choices=[(1, _("Active")), (0, _("Inactive"))],
                attrs={"class": "form-control select2"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["company"].queryset = Company.objects.filter(deleted=False).order_by("name")
        self.fields["country"].queryset = Country.objects.filter(deleted=False).order_by("name")
        self.fields["currency"].queryset = Currency.objects.filter(deleted=False).order_by("name")


class CustomerAddressForm(forms.ModelForm):
    class Meta:
        from apps.supplychain.models.customer_models import CustomerAddress
        model = CustomerAddress
        fields = [
            "customer",
            "type",
            "addressee",
            "full_address",
            "postal_code",
            "phone_1",
            "phone_2",
            "fax",
            "email",
            "website",
            "is_default",
            "status",
        ]
        widgets = {
            "customer": forms.Select(
                attrs={
                    "class": "form-control select2",
                    "required": "required",
                    "data-placeholder": _("Select Customer..."),
                }
            ),
            "type": forms.Select(
                attrs={
                    "class": "form-control select2",
                    "required": "required",
                }
            ),
            "addressee": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Zuellig Pharma Limited / Otsuka H.K."),
                    "required": "required",
                }
            ),
            "full_address": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Complete shipping or consignee address"),
                    "required": "required",
                }
            ),
            "postal_code": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Postal Code")}
            ),
            "phone_1": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("+852 2881 6299")}
            ),
            "phone_2": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Alternative Phone")}
            ),
            "fax": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Fax Number")}
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": _("shipping@company.com")}
            ),
            "website": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("https://...")}
            ),
            "is_default": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "status": forms.Select(
                choices=[(1, _("Active")), (0, _("Inactive"))],
                attrs={"class": "form-control select2"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(deleted=False).order_by("name")


class CustomerContactForm(forms.ModelForm):
    class Meta:
        from apps.supplychain.models.customer_models import CustomerContact
        model = CustomerContact
        fields = [
            "customer",
            "first_name",
            "mid_name",
            "last_name",
            "title",
            "phone",
            "mobile",
            "email",
            "is_primary",
            "status",
        ]
        widgets = {
            "customer": forms.Select(
                attrs={
                    "class": "form-control select2",
                    "required": "required",
                    "data-placeholder": _("Select Customer..."),
                }
            ),
            "first_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("First Name (e.g. Sung)"),
                    "required": "required",
                }
            ),
            "mid_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Middle Name")}
            ),
            "last_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Last Name (e.g. Duckyong)")}
            ),
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("Job Title (e.g. Deputy Managing Director)"),
                }
            ),
            "phone": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Office Telephone")}
            ),
            "mobile": forms.TextInput(
                attrs={"class": "form-control", "placeholder": _("Mobile Phone")}
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": _("contact@company.com")}
            ),
            "is_primary": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "status": forms.Select(
                choices=[(1, _("Active")), (0, _("Inactive"))],
                attrs={"class": "form-control select2"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(deleted=False).order_by("name")

