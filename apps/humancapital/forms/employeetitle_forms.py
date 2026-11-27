# ╔════════════════════════════════════════════════════════════╗
# ║  Name: EmployeeTitleForm                                   ║
# ║  Type: Forms                                               ║
# ║  Purpose: Form for Employee Level / Title CRUD operations   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/forms/employeetitle_forms.py      ║
# ║  Created: Oct/20-2026 by HiveForest                        ║
# ║  Updates: Oct/20-2026 - Standard modelform with validation ║
# ╚════════════════════════════════════════════════════════════╝

from django import forms
from django.utils.translation import gettext_lazy as _
from apps.humancapital.models.employee_models import EmployeeTitle


class EmployeeTitleForm(forms.ModelForm):
    class Meta:
        model = EmployeeTitle
        fields = [
            "code",
            "name",
            "initial",
            "shortname",
            "description",
            "status",
        ]
        widgets = {
            "code": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. MGR, DIR, SPV"),
                    "required": "required",
                    "style": "text-transform: uppercase;",
                }
            ),
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Manager, Director, Supervisor"),
                    "required": "required",
                }
            ),
            "initial": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. M, D, S"),
                }
            ),
            "shortname": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": _("e.g. Mgr, Dir, Spv"),
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": _("Role scope, qualifications, or title description..."),
                }
            ),
            "status": forms.Select(
                choices=[(1, _("Active")), (0, _("Inactive"))],
                attrs={"class": "form-control select2"},
            ),
        }

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip().upper()
        if not code:
            raise forms.ValidationError(_("Code is required."))
        qs = EmployeeTitle.objects.filter(code=code, deleted=False)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("Employee Title with this code already exists."))
        return code

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise forms.ValidationError(_("Name is required."))
        return name
