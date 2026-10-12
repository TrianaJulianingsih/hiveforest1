from decimal import Decimal, InvalidOperation

from django import forms
from django.core.exceptions import ValidationError
from django.utils.text import slugify

from apps.humancapital.models import Position
from apps.sales.models import CycleTarget, Product


class CycleTargetImportForm(forms.Form):
    file = forms.FileField(
        label="Import file",
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control-file",
                "accept": ".csv,.xlsx,.xls",
            }
        ),
    )


class CycleTargetForm(forms.ModelForm):
    class Meta:
        model = CycleTarget
        fields = [
            "item",
            "mr",
            "am",
            "rm",
            "month",
            "year",
            "type",
            "qty",
            "value",
            "version",
            "remark",
        ]
        widgets = {
            "item": forms.Select(attrs={"class": "form-control select2"}),
            "mr": forms.Select(attrs={"class": "form-control select2"}),
            "am": forms.Select(attrs={"class": "form-control select2"}),
            "rm": forms.Select(attrs={"class": "form-control select2"}),
            "month": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
            "year": forms.NumberInput(attrs={"class": "form-control", "min": 2000, "max": 2100}),
            "type": forms.TextInput(attrs={"class": "form-control", "maxlength": 10}),
            "qty": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "value": forms.NumberInput(attrs={"class": "form-control", "min": 0, "step": "0.01"}),
            "version": forms.NumberInput(attrs={"class": "form-control", "min": 0, "step": "0.1"}),
            "remark": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["item"].queryset = Product.objects.select_related(
            "subgroup", "subgroup__group"
        ).filter(deleted=False).order_by("name")
        self.fields["mr"].queryset = Position.objects.filter(deleted=False).order_by("name")
        self.fields["am"].queryset = Position.objects.filter(deleted=False).order_by("name")
        self.fields["rm"].queryset = Position.objects.filter(deleted=False).order_by("name")

        self.fields["item"].required = True
        self.fields["month"].required = True
        self.fields["year"].required = True
        self.fields["type"].required = True
        self.fields["qty"].required = True
        self.fields["version"].required = True

    def clean_month(self):
        month = self.cleaned_data.get("month")
        if month is None or month < 1 or month > 12:
            raise ValidationError("Month must be between 1 and 12.")
        return month

    def clean_year(self):
        year = self.cleaned_data.get("year")
        if year is None or year < 2000 or year > 2100:
            raise ValidationError("Year must be between 2000 and 2100.")
        return year

    def clean_type(self):
        cycle_type = (self.cleaned_data.get("type") or "").strip()
        if not cycle_type:
            raise ValidationError("Type is required.")
        return cycle_type.upper()

    def clean_version(self):
        version = self.cleaned_data.get("version")
        if version in (None, ""):
            raise ValidationError("Version is required.")

        try:
            return Decimal(version).quantize(Decimal("0.1"))
        except (InvalidOperation, TypeError):
            raise ValidationError("Version is invalid.")

    def clean(self):
        cleaned_data = super().clean()
        item = cleaned_data.get("item")
        month = cleaned_data.get("month")
        year = cleaned_data.get("year")
        cycle_type = cleaned_data.get("type")
        version = cleaned_data.get("version")

        if not item or month is None or year is None or not cycle_type or version is None:
            return cleaned_data

        subgroup = item.subgroup
        group = subgroup.group if subgroup else None
        code = self.build_code(
            year=year,
            month=month,
            group_id=group.id if group else None,
            subgroup_id=subgroup.id if subgroup else None,
            item_id=item.id,
            cycle_type=cycle_type,
            version=version,
        )

        queryset = CycleTarget.objects.filter(code=code, deleted=False)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise ValidationError("Cycle Target with the same code already exists.")

        cleaned_data["generated_code"] = code
        cleaned_data["generated_name"] = self.build_name(
            year=year,
            month=month,
            group_id=group.id if group else None,
            subgroup_id=subgroup.id if subgroup else None,
            item_id=item.id,
        )
        return cleaned_data

    @staticmethod
    def build_code(*, year, month, group_id, subgroup_id, item_id, cycle_type, version):
        return (
            f"{year}{month}-{group_id or ''}-{subgroup_id or ''}-{item_id or ''}-"
            f"{cycle_type}-{version}"
        )

    @staticmethod
    def build_name(*, year, month, group_id, subgroup_id, item_id):
        return f"{year}{month}-{group_id or ''}-{subgroup_id or ''}-{item_id or ''}"

    def save(self, commit=True):
        instance = super().save(commit=False)
        item = self.cleaned_data["item"]
        subgroup = item.subgroup
        group = subgroup.group if subgroup else None

        instance.item = item
        instance.subgroup = subgroup
        instance.group = group
        instance.code = self.cleaned_data["generated_code"]
        instance.name = self.cleaned_data["generated_name"]
        instance.slug = slugify(instance.code)

        if commit:
            instance.save()

        return instance