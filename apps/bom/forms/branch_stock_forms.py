# ╔════════════════════════════════════════════════════════════╗
# ║  Name: BranchStockForm                                     ║
# ║  Type: Model Form                                          ║
# ║  Purpose: Form validation for Branch Stock management      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/forms/branch_stock_forms.py                ║
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝

from django import forms
from django.utils.translation import gettext_lazy as _
from apps.supplychain.models.distributions_models import BranchStock, Branch
from apps.sales.models.product_models import Product, ProductSubgroup, ProductGroup


class BranchStockForm(forms.ModelForm):
    class Meta:
        model = BranchStock
        fields = [
            "branch",
            "trx_date",
            "product",
            "product_name",
            "team",
            "group",
            "total_reg",
            "status",
            "description",
            "remark",
        ]
        widgets = {
            "branch": forms.Select(attrs={"class": "form-control select2", "required": "required"}),
            "trx_date": forms.DateInput(attrs={"class": "form-control", "type": "date", "required": "required"}),
            "product": forms.Select(attrs={"class": "form-control select2"}),
            "product_name": forms.TextInput(attrs={"class": "form-control", "placeholder": _("Product Name / Description")}),
            "team": forms.Select(attrs={"class": "form-control select2"}),
            "group": forms.Select(attrs={"class": "form-control select2"}),
            "total_reg": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "status": forms.Select(
                choices=[(1, _("Active")), (0, _("Inactive"))],
                attrs={"class": "form-control"},
            ),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "remark": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        product = cleaned_data.get("product")
        product_name = cleaned_data.get("product_name")

        if product and not product_name:
            cleaned_data["product_name"] = product.name or product.code

        if not cleaned_data.get("product_name"):
            self.add_error("product_name", _("Product Name is required."))

        return cleaned_data
