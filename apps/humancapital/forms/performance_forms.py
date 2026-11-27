# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Forms                                   ║
# ║  Type: Form                                                ║
# ║  Purpose: Performance Models, Groups, Goals, Levels Forms  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/forms/performance_forms.py        ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from decimal import Decimal

from dal import autocomplete
from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from apps.humancapital.models import Employee, Position
from apps.humancapital.models.employee_models import EmployeeLevel
from apps.humancapital.models.performance_kpi_models import (
    EmployeeKPILine,
    EmployeeKPIPeriod,
    EmployeeLevelKpiMapping,
    EmployeeLevelPaWeight,
    KpiLevel,
    PerformanceDataSource,
    PerformanceGoal,
    PerformanceGroup,
    PerformanceModel,
    PerformanceObjective,
)
from apps.humancapital.performance_utils import resolve_owner_employee

STATUS_CHOICES = ((1, "Active"), (0, "Inactive"))


def performance_group_choice_label(group):
    """Display model code, group code, and name in dropdowns."""
    model_code = ""
    if getattr(group, "performance_model_id", None):
        model_code = group.performance_model.code
    code_part = f"{model_code}:{group.code}" if model_code else group.code
    if group.name:
        return f"{code_part} — {group.name}"
    return code_part


def performance_data_source_choice_label(source):
    group_label = performance_group_choice_label(source.performance_group)
    label = f"{group_label} / {source.code}"
    if source.name:
        label = f"{label} — {source.name}"
    return label


def employee_choice_label(employee):
    return employee.name or employee.code or str(employee)


def position_choice_label(position):
    if position.name:
        return f"{position.code} — {position.name}"
    return position.code


class PerformanceModelForm(forms.ModelForm):
    code = forms.CharField(
        label=_("Code"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    name = forms.CharField(
        label=_("Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm w-50"}),
    )
    initial = forms.CharField(
        label=_("Initial"),
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    shortname = forms.CharField(
        label=_("Shortname"),
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 25%;"}),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "placeholder": _("Short description"), "style": "height: 70px;"}
        ),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = PerformanceModel
        fields = ("code", "name", "initial", "shortname", "description", "status")

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip().upper()
        if not code:
            raise forms.ValidationError(_("Code is required."))
        qs = PerformanceModel.objects.filter(code=code, deleted=False)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("A performance model with this code already exists."))
        return code


class PerformanceGroupForm(forms.ModelForm):
    code = forms.CharField(
        label=_("Code"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    name = forms.CharField(
        label=_("Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm w-50"}),
    )
    performance_model = forms.ModelChoiceField(
        label=_("Performance model"),
        queryset=PerformanceModel.objects.none(),
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "placeholder": _("Short description"), "style": "height: 70px;"}
        ),
    )
    sort_order = forms.IntegerField(
        label=_("Sort order"),
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm w-auto", "min": 0, "style": "width: 10%;"}),
    )
    initial = forms.CharField(
        label=_("Initial"),
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    shortname = forms.CharField(
        label=_("Shortname"),
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 25%;"}),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = PerformanceGroup
        fields = (
            "performance_model",
            "code",
            "name",
            "description",
            "sort_order",
            "initial",
            "shortname",
            "status",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["performance_model"].queryset = PerformanceModel.objects.filter(
            deleted=False, status=1
        ).order_by("code")

    def clean(self):
        cleaned = super().clean()
        perf_model = cleaned.get("performance_model")
        code = cleaned.get("code")
        if perf_model and code:
            qs = PerformanceGroup.objects.filter(
                performance_model=perf_model, code=code, deleted=False
            )
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    _("A performance group with this code already exists for the selected model.")
                )
        return cleaned


class PerformanceDataSourceForm(forms.ModelForm):
    code = forms.CharField(
        label=_("Code"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    name = forms.CharField(
        label=_("Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm w-50"}),
    )
    performance_group = forms.ModelChoiceField(
        label=_("Performance group"),
        queryset=PerformanceGroup.objects.none(),
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "placeholder": _("Short description"), "style": "height: 70px;"}
        ),
    )
    measurement_unit = forms.ChoiceField(
        label=_("Measurement unit"),
        choices=PerformanceDataSource.MeasurementUnit.choices,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width: 20%;"}),
    )
    value = forms.DecimalField(
        label=_("Value"),
        required=True,
        widget=forms.NumberInput(
            attrs={"class": "form-control form-control-sm w-auto", "step": "0.0001", "style": "width: 20%;"}
        ),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = PerformanceDataSource
        fields = (
            "performance_group",
            "code",
            "name",
            "description",
            "measurement_unit",
            "value",
            "status",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["performance_group"]
        field.queryset = PerformanceGroup.objects.filter(
            deleted=False, status=1
        ).select_related("performance_model").order_by(
            "performance_model__code", "sort_order", "code"
        )
        field.label_from_instance = performance_group_choice_label

    def clean(self):
        cleaned = super().clean()
        perf_group = cleaned.get("performance_group")
        code = cleaned.get("code")
        if perf_group and code:
            qs = PerformanceDataSource.objects.filter(
                performance_group=perf_group, code=code, deleted=False
            )
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    _("A data source with this code already exists for the selected group.")
                )
        return cleaned


def _select2_multiple_widget(url, placeholder):
    return autocomplete.ModelSelect2Multiple(
        url=url,
        attrs={
            "data-placeholder": placeholder,
            "data-minimum-input-length": 0,
            "data-theme": "bootstrap4",
            "data-width": "100%",
            "class": "form-control form-control-sm hv-select2-multiple",
        },
    )


class PerformanceGoalForm(forms.ModelForm):
    code = forms.CharField(
        label=_("KPI ID"),
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-sm",
                "style": "width: 15%;",
                "placeholder": "FI.001",
            }
        ),
        help_text=_("Example: FI.001, CR.001, LG.002"),
    )
    name = forms.CharField(
        label=_("Key Performance Indicator"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm w-50"}),
    )
    cycle_year = forms.IntegerField(
        label=_("Cycle (year)"),
        min_value=2000,
        max_value=2100,
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm w-auto", "style": "width: 10%;"}),
    )
    weight = forms.DecimalField(
        label=_("Weight (%)"),
        required=True,
        min_value=0,
        max_value=100,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={"class": "form-control form-control-sm", "min": 0, "max": 100, "step": "0.01"}
        ),
    )
    target = forms.DecimalField(
        label=_("Target"),
        required=False,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm w-auto metric-manual-field",
                "step": "0.0001",
                "style": "width: 15%;",
            }
        ),
    )
    performance_group = forms.ModelChoiceField(
        label=_("Performance group"),
        queryset=PerformanceGroup.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    data_source = forms.ModelChoiceField(
        label=_("From data source"),
        queryset=PerformanceDataSource.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    measurement_unit = forms.ChoiceField(
        label=_("Measurement unit"),
        choices=[("", "---------")] + list(PerformanceGoal.MeasurementUnit.choices),
        required=False,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto metric-manual-field", "style": "width: 20%;"}),
    )
    goal_type = forms.ChoiceField(
        label=_("Type"),
        choices=PerformanceGoal.GoalType.choices,
        initial=PerformanceGoal.GoalType.FIXED,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width: 15%;"}),
    )
    assignment_positions = forms.ModelMultipleChoiceField(
        label=_("Assignment by position"),
        queryset=Position.objects.none(),
        required=False,
        widget=_select2_multiple_widget("humancapital:pos-autocomplete", _("All positions (leave empty)")),
    )
    assignment_employees = forms.ModelMultipleChoiceField(
        label=_("Assignment (custom employees)"),
        queryset=Employee.objects.none(),
        required=False,
        widget=_select2_multiple_widget("humancapital:emp-autocomplete", _("All employees (leave empty)")),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "placeholder": _("Short description"), "style": "height: 70px;"}
        ),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = PerformanceGoal
        fields = (
            "code",
            "name",
            "description",
            "cycle_year",
            "weight",
            "target",
            "performance_group",
            "data_source",
            "measurement_unit",
            "goal_type",
            "assignment_positions",
            "assignment_employees",
            "status",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["performance_group"].queryset = PerformanceGroup.objects.filter(
            deleted=False, status=1
        ).select_related("performance_model").order_by(
            "performance_model__code", "sort_order", "code"
        )
        self.fields["performance_group"].label_from_instance = performance_group_choice_label

        self.fields["data_source"].queryset = PerformanceDataSource.objects.filter(
            deleted=False, status=1
        ).select_related("performance_group", "performance_group__performance_model").order_by(
            "performance_group__performance_model__code",
            "performance_group__sort_order",
            "performance_group__code",
            "code",
        )
        self.fields["data_source"].label_from_instance = performance_data_source_choice_label

        pos_qs = Position.objects.filter(deleted=False, status=1).select_related(
            "organization", "title"
        ).order_by("code")
        emp_qs = Employee.objects.filter(deleted=False, status=1).order_by("name")
        if self.instance and self.instance.pk:
            pos_ids = self.instance.assignment_positions.values_list("pk", flat=True)
            emp_ids = self.instance.assignment_employees.values_list("pk", flat=True)
            pos_qs = pos_qs | Position.objects.filter(pk__in=pos_ids)
            emp_qs = emp_qs | Employee.objects.filter(pk__in=emp_ids)
        self.fields["assignment_positions"].queryset = pos_qs.distinct()
        self.fields["assignment_employees"].queryset = emp_qs.distinct()

        if not self.initial.get("cycle_year") and not self.data:
            from datetime import date

            self.initial["cycle_year"] = date.today().year
        if not self.data and not self.initial.get("goal_type"):
            self.initial["goal_type"] = PerformanceGoal.GoalType.FIXED

        if self.instance and self.instance.pk and self.instance.weight is not None:
            w = Decimal(self.instance.weight)
            if not self.data and "weight" not in self.initial:
                self.initial["weight"] = int(w) if w == w.to_integral_value() else w

    def clean(self):
        cleaned = super().clean()
        data_source = cleaned.get("data_source")
        cycle_year = cleaned.get("cycle_year")
        code = cleaned.get("code")

        cleaned["value"] = None
        performance_group = cleaned.get("performance_group")
        if data_source:
            cleaned["measurement_unit"] = data_source.measurement_unit
            cleaned["performance_group"] = data_source.performance_group
            if cleaned.get("target") is None and data_source.value is not None:
                cleaned["target"] = data_source.value
        elif not performance_group:
            self.add_error(
                "performance_group",
                _("Select a performance group so this goal appears in My KPI."),
            )
        if not data_source and cleaned.get("target") is None:
            self.add_error("target", _("Target is required when not using a data source."))

        if cycle_year and code:
            qs = PerformanceGoal.objects.filter(cycle_year=cycle_year, code=code, deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    _("A performance goal with this code already exists for the selected year.")
                )

        return cleaned


class EmployeeKPIPeriodManualForm(forms.ModelForm):
    class Meta:
        model = EmployeeKPIPeriod
        fields = ("employee", "year", "company_name")
        widgets = {
            "employee": forms.Select(attrs={"class": "form-control form-control-sm"}),
            "year": forms.NumberInput(
                attrs={"class": "form-control form-control-sm", "min": 2000, "max": 2100}
            ),
            "company_name": forms.TextInput(
                attrs={"class": "form-control form-control-sm", "placeholder": _("Company")}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = Employee.objects.filter(
            deleted=False, status=1
        ).select_related("person").order_by("name")
        self.fields["employee"].label = _("Employee")
        self.fields["year"].label = _("Year")
        self.fields["company_name"].label = _("Company name")

    def clean(self):
        cleaned = super().clean()
        emp = cleaned.get("employee")
        year = cleaned.get("year")
        if emp and year:
            qs = EmployeeKPIPeriod.objects.filter(employee=emp, year=year, deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    _("A KPI period for this employee and year already exists.")
                )
        return cleaned


class EmployeeKPILineManualForm(forms.ModelForm):
    class Meta:
        model = EmployeeKPILine
        fields = (
            "line_no",
            "external_code",
            "performance_group",
            "performance_objective",
            "indicator",
            "uom",
            "weight",
            "target",
            "achievement",
            "final_score",
            "notes",
        )
        widgets = {
            "line_no": forms.NumberInput(attrs={"class": "form-control form-control-sm", "min": 1}),
            "external_code": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
            "performance_group": forms.Select(attrs={"class": "form-control form-control-sm"}),
            "performance_objective": forms.Select(attrs={"class": "form-control form-control-sm"}),
            "indicator": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
            "uom": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
            "weight": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
            "target": forms.Textarea(attrs={"class": "form-control form-control-sm", "rows": 2}),
            "achievement": forms.Textarea(attrs={"class": "form-control form-control-sm", "rows": 2}),
            "final_score": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
            "notes": forms.TextInput(attrs={"class": "form-control form-control-sm"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["performance_group"].queryset = PerformanceGroup.objects.filter(
            deleted=False, status=1
        ).select_related("performance_model").order_by(
            "performance_model__code", "sort_order", "code"
        )
        self.fields["performance_group"].required = False
        self.fields["performance_objective"].queryset = PerformanceObjective.objects.filter(
            deleted=False, status=1
        ).select_related("performance_group").order_by("code")
        self.fields["performance_objective"].required = False
        self.fields["line_no"].label = _("No.")
        self.fields["external_code"].label = _("External code / KPI ID")
        self.fields["performance_group"].label = _("Performance group")
        self.fields["performance_objective"].label = _("Objective (optional)")
        self.fields["indicator"].label = _("KPI indicator")
        self.fields["uom"].label = _("UoM")
        self.fields["weight"].label = _("Weight")
        self.fields["target"].label = _("Target")
        self.fields["achievement"].label = _("Achievement")
        self.fields["final_score"].label = _("Final score")
        self.fields["notes"].label = _("Notes / Keterangan")


def get_kpi_line_formset(extra=1):
    return inlineformset_factory(
        EmployeeKPIPeriod,
        EmployeeKPILine,
        form=EmployeeKPILineManualForm,
        extra=extra,
        can_delete=True,
        min_num=0,
        validate_min=False,
    )


class KpiLevelForm(forms.ModelForm):
    code = forms.CharField(
        label=_("Code"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    name = forms.CharField(
        label=_("Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm w-50"}),
    )
    level_no = forms.IntegerField(
        label=_("KPI level no."),
        required=True,
        min_value=1,
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm w-auto", "min": 1, "style": "width: 10%;"}),
    )
    sort_order = forms.IntegerField(
        label=_("Sort order"),
        required=False,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm w-auto", "min": 0, "style": "width: 10%;"}),
    )
    initial = forms.CharField(
        label=_("Initial"),
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 15%;"}),
    )
    shortname = forms.CharField(
        label=_("Shortname"),
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "style": "width: 25%;"}),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control form-control-sm", "placeholder": _("Short description"), "style": "height: 70px;"}
        ),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = KpiLevel
        fields = ("code", "name", "level_no", "sort_order", "initial", "shortname", "description", "status")

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip().upper()
        if not code:
            raise forms.ValidationError(_("Code is required."))
        qs = KpiLevel.objects.filter(code=code, deleted=False)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("A KPI level with this code already exists."))
        return code


class EmployeeLevelKpiMappingForm(forms.ModelForm):
    employee_level = forms.ModelChoiceField(
        label=_("Employee level"),
        queryset=EmployeeLevel.objects.none(),
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    kpi_level = forms.ModelChoiceField(
        label=_("KPI level"),
        queryset=KpiLevel.objects.none(),
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = EmployeeLevelKpiMapping
        fields = ("employee_level", "kpi_level", "description", "status")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        mapped_ids = EmployeeLevelKpiMapping.objects.filter(deleted=False).values_list(
            "employee_level_id", flat=True
        )
        level_qs = EmployeeLevel.objects.filter(status=1, deleted=False).order_by("sort_rank", "name")
        if self.instance and self.instance.pk and self.instance.employee_level_id:
            level_qs = level_qs | EmployeeLevel.objects.filter(pk=self.instance.employee_level_id)
        else:
            level_qs = level_qs.exclude(pk__in=mapped_ids)
        self.fields["employee_level"].queryset = level_qs.distinct().order_by("sort_rank", "name")
        self.fields["kpi_level"].queryset = KpiLevel.objects.filter(deleted=False, status=1).order_by(
            "sort_order", "level_no", "code"
        )


class EmployeeLevelPaWeightForm(forms.ModelForm):
    employee_level = forms.ModelChoiceField(
        label=_("Employee level"),
        queryset=EmployeeLevel.objects.none(),
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-50"}),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control form-control-sm w-auto", "style": "width:15%;"}),
    )

    class Meta:
        model = EmployeeLevelPaWeight
        fields = ("employee_level", "description", "status")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        weighted_ids = EmployeeLevelPaWeight.objects.filter(deleted=False).values_list(
            "employee_level_id", flat=True
        )
        level_qs = EmployeeLevel.objects.filter(status=1, deleted=False).order_by("sort_rank", "name")
        if self.instance and self.instance.pk and self.instance.employee_level_id:
            level_qs = level_qs | EmployeeLevel.objects.filter(pk=self.instance.employee_level_id)
        else:
            level_qs = level_qs.exclude(pk__in=weighted_ids)
        self.fields["employee_level"].queryset = level_qs.distinct().order_by("sort_rank", "name")
