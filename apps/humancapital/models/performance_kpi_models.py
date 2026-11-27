# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance KPI Models                              ║
# ║  Type: Model                                               ║
# ║  Purpose: KPI, Performance Model, Goals, Levels, Rules      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/models/performance_kpi_models.py  ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated from apps.performance into HC        ║
# ╚════════════════════════════════════════════════════════════╝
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
        db_table = "humancapital_performance_performancemodel"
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
        db_table = "humancapital_performance_performancegroup"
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
        db_table = "humancapital_performance_performancedatasource"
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
        db_table = "humancapital_performance_performancegoal"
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
        db_table = "humancapital_performance_employeeperformancegoalentry"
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
        db_table = "humancapital_performance_kpilevel"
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
        db_table = "humancapital_performance_employeelevelkpimapping"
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
        db_table = "humancapital_performance_kpilevelgroupweight"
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
        db_table = "humancapital_performance_employeelevelpaweight"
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
        db_table = "humancapital_performance_paweightmodelweight"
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
        db_table = "humancapital_performance_performanceobjective"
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
        db_table = "humancapital_performance_levelobjectiverule"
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
        Employee,
        on_delete=models.CASCADE,
        related_name="kpi_periods",
        verbose_name=_("Employee"),
    )
    year = models.PositiveIntegerField(verbose_name=_("Year"))
    company_name = models.CharField(
        max_length=120, blank=True, default="", verbose_name=_("Company")
    )

    class Meta:
        db_table = "humancapital_performance_employeekpiperiod"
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
        db_table = "humancapital_performance_employeekpiline"
        verbose_name = _("Employee KPI line")
        verbose_name_plural = _("Employee KPI lines")
        ordering = ("period", "line_no")
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore items"),
        ]

    def __str__(self):
        return f"{self.period_id} #{self.line_no} {self.indicator[:40]}"


# ── KPI Redesign Models (Sheet, Core Values, Perspectives, Templates) ─────────

SOFT_DELETE_PERMS = [
    ("soft_delete", "Can delete items"),
    ("soft_restore", "Can restore items"),
]


class KpiPerspective(GenericAbstract):
    """Balanced scorecard perspective: Financial, Customer, Internal Process, Learning & Growth."""

    code = models.CharField(
        max_length=10,
        unique=True,
        verbose_name=_("Code"),
        help_text=_("Short letter shown on the sheet, e.g. F, C, BP, LG."),
    )
    kpi_prefix = models.CharField(
        max_length=10,
        blank=True,
        default="",
        verbose_name=_("KPI ID prefix"),
        help_text=_("New KPI IDs are numbered with this prefix, e.g. FI -> FI.001."),
    )
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name=_("Order"))

    class Meta:
        db_table = "humancapital_performance_kpiperspective"
        verbose_name = _("KPI perspective")
        verbose_name_plural = _("KPI perspectives")
        ordering = ("sort_order", "code")
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return self.name or self.code


class CoreValue(GenericAbstract):
    """SPICA core value: Synergize, Perseverance, Integrity, Creativity, Agile."""

    code = models.CharField(max_length=10, unique=True, verbose_name=_("Code"))
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name=_("Order"))

    class Meta:
        db_table = "humancapital_performance_corevalue"
        verbose_name = _("Core value")
        verbose_name_plural = _("Core values")
        ordering = ("sort_order", "code")
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return self.name or self.code


class CoreValueBehavior(GenericAbstract):
    """Behavior statement of a core value for one employee level."""

    core_value = models.ForeignKey(
        CoreValue,
        on_delete=models.CASCADE,
        related_name="behaviors",
        verbose_name=_("Core value"),
    )
    employee_level = models.ForeignKey(
        EmployeeLevel,
        on_delete=models.CASCADE,
        related_name="core_value_behaviors",
        verbose_name=_("Employee level"),
    )
    behavior = models.TextField(blank=True, default="", verbose_name=_("Behavior"))

    class Meta:
        db_table = "humancapital_performance_corevaluebehavior"
        verbose_name = _("Core value behavior")
        verbose_name_plural = _("Core value behaviors")
        ordering = ("employee_level__sort_rank", "core_value__sort_order")
        unique_together = [("core_value", "employee_level")]
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return f"{self.employee_level} / {self.core_value}"


class LevelWeight(GenericAbstract):
    """KPI vs core value weight of the final score for one employee level (e.g. 80 / 20)."""

    employee_level = models.OneToOneField(
        EmployeeLevel,
        on_delete=models.CASCADE,
        related_name="kpi_weight",
        verbose_name=_("Employee level"),
    )
    kpi_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=80, verbose_name=_("KPI (%)")
    )
    value_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=20, verbose_name=_("Core value (%)")
    )

    class Meta:
        db_table = "humancapital_performance_levelweight"
        verbose_name = _("Level weight")
        verbose_name_plural = _("Level weights")
        ordering = ("employee_level__sort_rank",)
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return f"{self.employee_level}: {self.kpi_pct}/{self.value_pct}"


class KpiPeriod(GenericAbstract):
    """Schedule of one KPI year. Outside a window employees cannot act; HR always can.

    A year without a period row, or an empty date, is not restricted.
    """

    year = models.PositiveIntegerField(unique=True, verbose_name=_("Year"))
    plan_start = models.DateField(null=True, blank=True, verbose_name=_("Target setting from"))
    plan_end = models.DateField(null=True, blank=True, verbose_name=_("Target setting until"))
    score_start = models.DateField(null=True, blank=True, verbose_name=_("Score filling from"))
    score_end = models.DateField(null=True, blank=True, verbose_name=_("Score filling until"))

    class Meta:
        db_table = "humancapital_performance_kpiperiod"
        verbose_name = _("KPI period")
        verbose_name_plural = _("KPI periods")
        ordering = ("-year",)
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return str(self.year)

    @staticmethod
    def _within(day, start, end):
        return (start is None or day >= start) and (end is None or day <= end)

    def plan_open(self, day):
        return self._within(day, self.plan_start, self.plan_end)

    def score_open(self, day):
        return self._within(day, self.score_start, self.score_end)


class KpiTemplate(GenericAbstract):
    """Reusable KPI rows (HR), offered when an employee creates a sheet.

    Suggested to employees whose current position or level matches; any template
    can still be picked.
    """

    positions = models.ManyToManyField(
        Position, blank=True, related_name="kpi_templates", verbose_name=_("Positions")
    )
    employee_levels = models.ManyToManyField(
        EmployeeLevel, blank=True, related_name="kpi_templates", verbose_name=_("Employee levels")
    )

    class Meta:
        db_table = "humancapital_performance_kpitemplate"
        verbose_name = _("KPI template")
        verbose_name_plural = _("KPI templates")
        ordering = ("name",)
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return self.name


class KpiSheet(GenericAbstract):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        WAITING = "waiting", _("Waiting approval")
        ACTIVE = "active", _("Filling score")
        SUBMITTED = "submitted", _("Submitted")

    class Source(models.TextChoices):
        IMPORT = "import", _("Excel import")
        COPY = "copy", _("Copied")
        TEMPLATE = "template", _("Template")
        MANUAL = "manual", _("Manual")

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="kpi_sheets",
        verbose_name=_("Employee"),
    )
    year = models.PositiveIntegerField(verbose_name=_("Year"))
    sheet_status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        verbose_name=_("Status"),
    )
    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.MANUAL,
        verbose_name=_("Source"),
    )
    source_file = models.FileField(
        upload_to="kpi/appraisal/%Y/",
        blank=True,
        null=True,
        verbose_name=_("Imported Excel"),
    )
    header = models.JSONField(default=dict, blank=True, verbose_name=_("Header"))
    kpi_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=80, verbose_name=_("KPI weight (%)")
    )
    value_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=20, verbose_name=_("Core value weight (%)")
    )
    disciplinary_score = models.PositiveSmallIntegerField(
        default=0, verbose_name=_("Disciplinary score")
    )
    disciplinary_weight_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=5, verbose_name=_("Disciplinary weight (%)")
    )
    development_notes = models.TextField(
        blank=True, default="", verbose_name=_("Development notes")
    )
    hr_note = models.TextField(
        blank=True,
        default="",
        verbose_name=_("HR note"),
        help_text=_("Reason when HR returns the targets or reopens the sheet."),
    )
    final_score = models.DecimalField(
        max_digits=8, decimal_places=4, null=True, blank=True, verbose_name=_("Final score")
    )
    rating = models.CharField(max_length=40, blank=True, default="", verbose_name=_("Rating"))
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("Targets approved at"))
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name=_("Submitted at"))

    class Meta:
        db_table = "humancapital_performance_kpisheet"
        verbose_name = _("KPI sheet")
        verbose_name_plural = _("KPI sheets")
        unique_together = [("employee", "year")]
        ordering = ("-year", "employee__name")
        permissions = SOFT_DELETE_PERMS + [
            ("manage_kpi", "Can manage every employee's KPI (HR)"),
        ]

    def __str__(self):
        return f"{self.employee} {self.year}"

    @property
    def targets_locked(self):
        return self.sheet_status in (self.Status.ACTIVE, self.Status.SUBMITTED)


class KpiItem(GenericAbstract):
    class ItemType(models.TextChoices):
        KPI = "kpi", _("KPI")
        VALUE = "value", _("Core value")

    sheet = models.ForeignKey(
        KpiSheet,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="items",
        verbose_name=_("Sheet"),
    )
    template = models.ForeignKey(
        KpiTemplate,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="items",
        verbose_name=_("Template"),
    )
    cascaded_from = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cascades",
        verbose_name=_("Cascaded from"),
        help_text=_("The superior's KPI this row was cascaded from."),
    )
    item_type = models.CharField(
        max_length=10,
        choices=ItemType.choices,
        default=ItemType.KPI,
        verbose_name=_("Type"),
    )
    perspective = models.ForeignKey(
        KpiPerspective,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="items",
        verbose_name=_("Perspective"),
    )
    core_value = models.ForeignKey(
        CoreValue,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="items",
        verbose_name=_("Core value"),
    )
    sort_order = models.PositiveIntegerField(default=0, verbose_name=_("Order"))
    objective = models.TextField(
        blank=True,
        default="",
        verbose_name=_("Strategic objective"),
        help_text=_("For core values: the behavior statement."),
    )
    code = models.CharField(max_length=30, blank=True, default="", verbose_name=_("KPI ID"))
    indicator = models.TextField(blank=True, default="", verbose_name=_("Key performance indicator"))
    uom = models.CharField(max_length=40, blank=True, default="", verbose_name=_("UoM"))
    weight = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Weight (%)"),
        help_text=_("Weights inside the KPI block and inside the core value block each sum to 100."),
    )
    band_5 = models.CharField(max_length=255, blank=True, default="", verbose_name=_("Target 5"))
    band_4 = models.CharField(max_length=255, blank=True, default="", verbose_name=_("Target 4"))
    band_3 = models.CharField(max_length=255, blank=True, default="", verbose_name=_("Target 3"))
    band_2 = models.CharField(max_length=255, blank=True, default="", verbose_name=_("Target 2"))
    band_1 = models.CharField(max_length=255, blank=True, default="", verbose_name=_("Target 1"))
    score = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name=_("Achievement (1-5)")
    )
    notes = models.CharField(max_length=500, blank=True, default="", verbose_name=_("Notes"))

    class Meta:
        db_table = "humancapital_performance_kpiitem"
        verbose_name = _("KPI item")
        verbose_name_plural = _("KPI items")
        ordering = ("sheet", "item_type", "sort_order", "pk")
        permissions = SOFT_DELETE_PERMS

    def __str__(self):
        return f"{self.sheet_id or self.template_id} {self.code or self.indicator[:40]}"

    @property
    def bands(self):
        return [(n, getattr(self, f"band_{n}")) for n in (5, 4, 3, 2, 1)]

    @property
    def final_score(self):
        if self.score is None or self.weight is None:
            return None
        return (Decimal(self.score) * self.weight / 100).quantize(Decimal("0.0001"))

