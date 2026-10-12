from decimal import Decimal, InvalidOperation

from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.base.models.abstract_models import GenericAbstract
from apps.humancapital.models.employee_models import Employee, EmployeeTitle, EmployeeLevel
from apps.humancapital.models.structure_models import Position


class PerformanceModel(GenericAbstract):
    code = models.CharField(max_length=20, unique=True, verbose_name=_("Code"))
    initial = models.CharField(
        max_length=50, blank=True, default="", verbose_name=_("Initial")
    )
    shortname = models.CharField(
        max_length=50, blank=True, default="", verbose_name=_("Short name")
    )

    class Meta:
        verbose_name = _("Performance model")
        verbose_name_plural = _("Performance models")
        ordering = ("code",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return self.name or self.code


class PerformanceGroup(GenericAbstract):
    performance_model = models.ForeignKey(
        PerformanceModel,
        on_delete=models.CASCADE,
        related_name="groups",
        verbose_name=_("Performance model"),
    )
    code = models.CharField(max_length=20, verbose_name=_("Code"))
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name=_("Order"))
    initial = models.CharField(
        max_length=50, blank=True, default="", verbose_name=_("Initial")
    )
    shortname = models.CharField(
        max_length=50, blank=True, default="", verbose_name=_("Short name")
    )

    class Meta:
        verbose_name = _("Performance group")
        verbose_name_plural = _("Performance groups")
        ordering = ("performance_model", "sort_order", "code")
        unique_together = [("performance_model", "code")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.performance_model.code}:{self.code}"


class PerformanceDataSource(GenericAbstract):
    class MeasurementUnit(models.TextChoices):
        PERCENT = "percent", _("%")
        NUMBER = "number", _("Number")
        RUPIAH = "rupiah", _("Rupiah")

    performance_group = models.ForeignKey(
        PerformanceGroup,
        on_delete=models.CASCADE,
        related_name="data_sources",
        verbose_name=_("Performance group"),
    )
    code = models.CharField(max_length=30, verbose_name=_("Code"))
    measurement_unit = models.CharField(
        max_length=20,
        choices=MeasurementUnit.choices,
        default=MeasurementUnit.NUMBER,
        verbose_name=_("Measurement unit"),
    )
    value = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        default=0,
        verbose_name=_("Value"),
    )

    class Meta:
        verbose_name = _("Performance data source")
        verbose_name_plural = _("Performance data sources")
        ordering = ("performance_group", "code")
        unique_together = [("performance_group", "code")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.performance_group_id}:{self.code}"


class PerformanceGoal(GenericAbstract):
    class GoalType(models.TextChoices):
        CUSTOM = "custom", _("Custom")
        FIXED = "fixed", _("Fixed")

    class MeasurementUnit(models.TextChoices):
        PERCENT = "percent", _("%")
        NUMBER = "number", _("Number")
        RUPIAH = "rupiah", _("Rupiah")

    code = models.CharField(max_length=30, verbose_name=_("Code"))
    owner = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="owned_performance_goals",
        verbose_name=_("Owner"),
    )
    cycle_year = models.PositiveIntegerField(verbose_name=_("Cycle (year)"))
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        verbose_name=_("Weight (%)"),
    )
    target = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Target"),
        help_text=_("Default numeric target for My KPI; employees fill achievement only."),
    )
    performance_group = models.ForeignKey(
        PerformanceGroup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goals",
        verbose_name=_("Performance group"),
        help_text=_("Used to place this goal in My KPI sections (IP / SPC / DSC)."),
    )
    data_source = models.ForeignKey(
        PerformanceDataSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goals",
        verbose_name=_("From data source"),
    )
    measurement_unit = models.CharField(
        max_length=20,
        choices=MeasurementUnit.choices,
        null=True,
        blank=True,
        verbose_name=_("Measurement unit"),
    )
    value = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Value"),
    )
    goal_type = models.CharField(
        max_length=20,
        choices=GoalType.choices,
        default=GoalType.FIXED,
        verbose_name=_("Type"),
    )
    assignment_positions = models.ManyToManyField(
        Position,
        blank=True,
        related_name="performance_goals",
        verbose_name=_("Assignment by position"),
    )
    assignment_employees = models.ManyToManyField(
        Employee,
        blank=True,
        related_name="assigned_performance_goals",
        verbose_name=_("Assignment (custom employees)"),
    )

    class Meta:
        verbose_name = _("Performance goal")
        verbose_name_plural = _("Performance goals")
        ordering = ("-cycle_year", "code")
        unique_together = [("cycle_year", "code")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.cycle_year}:{self.code}"

    @property
    def uses_data_source(self):
        return self.data_source_id is not None

    @property
    def assigns_to_all(self):
        """Empty position and employee lists mean the goal applies to ALL."""
        if not self.pk:
            return True
        return (
            not self.assignment_positions.exists()
            and not self.assignment_employees.exists()
        )

    def get_performance_group(self):
        if self.performance_group_id:
            return self.performance_group
        if self.data_source_id and self.data_source.performance_group_id:
            return self.data_source.performance_group
        return None

    def get_default_target(self):
        if self.target is not None:
            return self.target
        if self.value is not None:
            return self.value
        if self.data_source_id and self.data_source.value is not None:
            return self.data_source.value
        return None

    def get_default_achievement(self):
        """Achievement from linked data source (My KPI auto-fill)."""
        if self.data_source_id and self.data_source.value is not None:
            return self.data_source.value
        return None

    @property
    def weight_percent_display(self):
        if self.weight is None:
            return ""
        try:
            w = Decimal(self.weight)
        except (InvalidOperation, TypeError):
            return str(self.weight)
        if w == w.to_integral_value():
            return f"{int(w)}%"
        normalized = w.normalize()
        return f"{normalized}%"


class EmployeePerformanceGoalEntry(GenericAbstract):
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="performance_goal_entries",
        verbose_name=_("Employee"),
    )
    performance_goal = models.ForeignKey(
        PerformanceGoal,
        on_delete=models.CASCADE,
        related_name="entries",
        verbose_name=_("Performance goal"),
    )
    cycle_year = models.PositiveIntegerField(verbose_name=_("Cycle (year)"))
    weight = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Weight"),
    )
    target = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Target"),
    )
    achievement = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Achievement"),
    )
    final_score = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Final score"),
    )
    notes = models.CharField(
        max_length=500,
        blank=True,
        default="",
        verbose_name=_("Notes"),
    )

    class Meta:
        verbose_name = _("Employee performance goal entry")
        verbose_name_plural = _("Employee performance goal entries")
        ordering = ("-cycle_year", "performance_goal__code")
        unique_together = [("employee", "performance_goal", "cycle_year")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.employee_id} {self.cycle_year} {self.performance_goal_id}"


class KpiLevel(GenericAbstract):
    code = models.CharField(max_length=20, unique=True, verbose_name=_("Code"))
    initial = models.CharField(
        max_length=50, blank=True, default="", verbose_name=_("Initial")
    )
    shortname = models.CharField(
        max_length=50, blank=True, default="", verbose_name=_("Short name")
    )
    level_no = models.PositiveSmallIntegerField(
        default=1,
        verbose_name=_("KPI level no."),
        help_text=_("Numeric KPI tier used in rules and reporting (e.g. 1, 2, 3)."),
    )
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name=_("Order"))

    class Meta:
        verbose_name = _("KPI level")
        verbose_name_plural = _("KPI levels")
        ordering = ("sort_order", "level_no", "code")
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return self.name or f"L{self.level_no}"


class EmployeeLevelKpiMapping(GenericAbstract):
    employee_level = models.OneToOneField(
        EmployeeLevel,
        on_delete=models.CASCADE,
        related_name="kpi_mapping",
        verbose_name=_("Employee level"),
    )
    kpi_level = models.ForeignKey(
        KpiLevel,
        on_delete=models.PROTECT,
        related_name="employee_level_mappings",
        verbose_name=_("KPI level"),
    )

    class Meta:
        verbose_name = _("Employee level KPI mapping")
        verbose_name_plural = _("Employee level KPI mappings")
        ordering = ("employee_level__sort_rank",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.employee_level} → {self.kpi_level}"


class KpiLevelGroupWeight(GenericAbstract):
    """Bobot perspektif (Performance Group) per KPI Level."""

    kpi_level = models.ForeignKey(
        KpiLevel,
        on_delete=models.CASCADE,
        related_name="group_weights",
        verbose_name=_("KPI level"),
    )
    performance_group = models.ForeignKey(
        PerformanceGroup,
        on_delete=models.CASCADE,
        related_name="kpi_level_weights",
        verbose_name=_("Performance group"),
    )
    bobot = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        verbose_name=_("Bobot (%)"),
    )

    class Meta:
        verbose_name = _("KPI level group weight")
        verbose_name_plural = _("KPI level group weights")
        ordering = ("kpi_level", "performance_group__sort_order", "performance_group__code")
        unique_together = [("kpi_level", "performance_group")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.kpi_level} / {self.performance_group}: {self.bobot}%"


class EmployeeLevelPaWeight(GenericAbstract):
    """Overall PA weight per employee level, distributed across Performance Models."""

    employee_level = models.OneToOneField(
        EmployeeLevel,
        on_delete=models.CASCADE,
        related_name="pa_weight",
        verbose_name=_("Employee level"),
    )

    class Meta:
        verbose_name = _("Employee level PA weight")
        verbose_name_plural = _("Employee level PA weights")
        ordering = ("employee_level__sort_rank",)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.employee_level} PA Weight"


class PaWeightModelWeight(GenericAbstract):
    """Bobot per Performance Model (IP / SPICA / Disciplinary) untuk satu PA weight."""

    pa_weight = models.ForeignKey(
        EmployeeLevelPaWeight,
        on_delete=models.CASCADE,
        related_name="model_weights",
        verbose_name=_("PA weight"),
    )
    performance_model = models.ForeignKey(
        PerformanceModel,
        on_delete=models.CASCADE,
        related_name="pa_weight_entries",
        verbose_name=_("Performance model"),
    )
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        verbose_name=_("Weight (%)"),
    )

    class Meta:
        verbose_name = _("PA weight model weight")
        verbose_name_plural = _("PA weight model weights")
        ordering = ("pa_weight", "performance_model__code")
        unique_together = [("pa_weight", "performance_model")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.pa_weight} / {self.performance_model}: {self.weight}%"


class PerformanceObjective(GenericAbstract):

    performance_model = models.ForeignKey(
        PerformanceModel,
        on_delete=models.CASCADE,
        related_name="objectives",
        verbose_name=_("Performance model"),
    )
    performance_group = models.ForeignKey(
        PerformanceGroup,
        on_delete=models.CASCADE,
        related_name="objectives",
        verbose_name=_("Performance group"),
    )
    code = models.CharField(max_length=30, verbose_name=_("Code"))
    perf_code = models.CharField(max_length=30, verbose_name=_("Perf code"))
    level_label = models.CharField(
        max_length=80, blank=True, default="", verbose_name=_("Level label")
    )
    objective = models.TextField(blank=True, default="", verbose_name=_("Objective"))

    class Meta:
        verbose_name = _("Performance objective")
        verbose_name_plural = _("Performance objectives")
        ordering = ("performance_model", "code")
        unique_together = [("performance_model", "code")]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return self.perf_code


class LevelObjectiveRule(GenericAbstract):

    employee_level = models.ForeignKey(
        EmployeeLevel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_level_rules",
        verbose_name=_("Employee level"),
    )
    employee_title = models.ForeignKey(
        EmployeeTitle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_level_title_rules",
        verbose_name=_("Employee title (legacy)"),
    )
    level_name = models.CharField(
        max_length=80,
        blank=True,
        default="",
        verbose_name=_("Level name (fallback)"),
        help_text=_("Used when title FK is not matched."),
    )
    site_code = models.CharField(
        max_length=40, blank=True, default="", verbose_name=_("Site code")
    )
    period_year = models.PositiveIntegerField(verbose_name=_("Period (year)"))
    performance_model = models.ForeignKey(
        PerformanceModel,
        on_delete=models.CASCADE,
        related_name="level_rules",
        verbose_name=_("Performance model"),
    )
    performance_group = models.ForeignKey(
        PerformanceGroup,
        on_delete=models.CASCADE,
        related_name="level_rules",
        verbose_name=_("Performance group"),
    )
    perf_code = models.CharField(max_length=40, verbose_name=_("Perf code"))
    rule_label = models.CharField(
        max_length=120, blank=True, default="", verbose_name=_("Label")
    )
    external_rule_id = models.CharField(
        max_length=40, blank=True, default="", verbose_name=_("External rule id")
    )

    class Meta:
        verbose_name = _("Level objective rule")
        verbose_name_plural = _("Level objective rules")
        ordering = ("period_year", "site_code", "perf_code")
        indexes = [
            models.Index(fields=["period_year", "site_code"]),
        ]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.period_year} {self.perf_code}"


class EmployeeKPIPeriod(GenericAbstract):

    employee = models.ForeignKey(
        "humancapital.Employee",
        on_delete=models.CASCADE,
        related_name="kpi_periods",
        verbose_name=_("Employee"),
    )
    year = models.PositiveIntegerField(verbose_name=_("Year"))
    company_name = models.CharField(
        max_length=120, blank=True, default="", verbose_name=_("Company")
    )

    class Meta:
        verbose_name = _("Employee KPI period")
        verbose_name_plural = _("Employee KPI periods")
        unique_together = [("employee", "year")]
        ordering = ("-year", "employee__name")
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
            ("import_kpi", "Can import KPI recap data"),
        ]

    def __str__(self):
        return f"{self.employee} {self.year}"


class EmployeeKPILine(GenericAbstract):
    
    period = models.ForeignKey(
        EmployeeKPIPeriod,
        on_delete=models.CASCADE,
        related_name="lines",
        verbose_name=_("Period"),
    )
    performance_group = models.ForeignKey(
        PerformanceGroup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_lines",
        verbose_name=_("Performance group"),
    )
    performance_objective = models.ForeignKey(
        PerformanceObjective,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_lines",
        verbose_name=_("Objective"),
    )
    line_no = models.PositiveIntegerField(default=1, verbose_name=_("Line no"))
    external_code = models.CharField(
        max_length=80,
        blank=True,
        default="",
        verbose_name=_("External code"),
    )
    indicator = models.CharField(max_length=255, verbose_name=_("KPI indicator"))
    uom = models.CharField(max_length=40, blank=True, default="", verbose_name=_("UoM"))
    weight = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Weight"),
    )
    target = models.TextField(blank=True, default="", verbose_name=_("Target"))
    achievement = models.TextField(blank=True, default="", verbose_name=_("Achievement"))
    final_score = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name=_("Final score"),
    )
    notes = models.CharField(
        max_length=500, blank=True, default="", verbose_name=_("Notes")
    )

    class Meta:
        verbose_name = _("Employee KPI line")
        verbose_name_plural = _("Employee KPI lines")
        ordering = ("period", "line_no")
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.period_id} #{self.line_no} {self.indicator[:40]}"
