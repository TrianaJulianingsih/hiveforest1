# ╔════════════════════════════════════════════════════════════╗
# ║  Name: OutletForm                                          ║
# ║  Type: Form                                                ║
# ║  Purpose: Form for viewing and editing distributor outlets ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/forms/outlet_forms.py                    ║
# ║  Created: 2026-10-19 by Antigravity                        ║
# ║  Updates: 2026-10-19 - Initial creation                    ║
# ╚════════════════════════════════════════════════════════════╝

from django import forms
from apps.sales.models.customer_models import Outlet, Customer, CustomerType, OutletGroup
from apps.supplychain.models.distributions_models import Distributor, Branch
from apps.base.choices import STATUS_CHOICES


class OutletForm(forms.ModelForm):
    status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control select2"}),
        required=False,
    )

    class Meta:
        model = Outlet
        fields = [
            "name",
            "code",
            "code1",
            "code2",
            "custtype",
            "distributor",
            "branch",
            "customer",
            "outletgroup",
            "address",
            "status",
            "remark",
            "description",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "required": "required"}),
            "code": forms.TextInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "code1": forms.TextInput(attrs={"class": "form-control"}),
            "code2": forms.TextInput(attrs={"class": "form-control"}),
            "custtype": forms.Select(attrs={"class": "form-control select2"}),
            "distributor": forms.Select(attrs={"class": "form-control select2"}),
            "branch": forms.Select(attrs={"class": "form-control select2"}),
            "customer": forms.Select(attrs={"class": "form-control select2"}),
            "outletgroup": forms.Select(attrs={"class": "form-control select2"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "remark": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Optimize queryset choices for FK fields
        self.fields["distributor"].queryset = Distributor.objects.filter(deleted=False).order_by("name")
        self.fields["branch"].queryset = Branch.objects.filter(deleted=False).order_by("name")
        self.fields["custtype"].queryset = CustomerType.objects.filter(deleted=False).order_by("name")
        self.fields["outletgroup"].queryset = OutletGroup.objects.filter(deleted=False).order_by("name")
        # Customer can have many records, limit to non-deleted
        self.fields["customer"].queryset = Customer.objects.filter(deleted=False).order_by("name")
