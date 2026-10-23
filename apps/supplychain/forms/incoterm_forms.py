# ============================================================
#  Name: IncotermForm
#  Type: Form
#  Purpose: Form for Master Incoterms CRUD operations
# ╟╢
#  Path: apps/supplychain/forms/incoterm_forms.py
#  Created: Oct/19-2026 by Faisal S
#  Updates: Oct/19-2026 - Initial creation
# ============================================================

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.supplychain.models.incoterm_models import Incoterm


class IncotermForm(forms.ModelForm):
    class Meta:
        model = Incoterm
        fields = [
            "code",
            "name",
            "description",
            "status",
        ]
        widgets = {
            "code": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. FOB, CIF, EXW"),
                    "required": "required",
                    "style": "text-transform: uppercase;",
                }
            ),
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. FOB - Free on Board"),
                    "required": "required",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Detailed rules, responsibility of seller & buyer..."),
                }
            ),
            "status": forms.Select(
                choices=[(1, _("Active")), (0, _("Inactive"))],
                attrs={"class": "form-control select2"},
            ),
        }

    def clean_code(self):
        code = self.cleaned_data.get("code", "").strip().upper()
        qs = Incoterm.objects.filter(code=code, deleted=False)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("Incoterm with this code already exists."))
        return code
