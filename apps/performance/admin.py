from django.contrib import admin

from apps.performance.models import (
    EmployeeKPILine,
    EmployeeKPIPeriod,
    EmployeeLevelKpiMapping,
    EmployeeLevelPaWeight,
    EmployeePerformanceGoalEntry,
    KpiLevel,
    KpiLevelGroupWeight,
    LevelObjectiveRule,
    PaWeightModelWeight,
    PerformanceDataSource,
    PerformanceGoal,
    PerformanceGroup,
    PerformanceModel,
    PerformanceObjective,
)


@admin.register(PerformanceModel)
class PerformanceModelAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "shortname", "initial", "status")
    search_fields = ("code", "name", "shortname")
    list_filter = ("status",)
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(PerformanceGroup)
class PerformanceGroupAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "performance_model", "sort_order", "initial")
    list_filter = ("performance_model", "status")
    search_fields = ("code", "name", "shortname")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(PerformanceDataSource)
class PerformanceDataSourceAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "performance_group", "measurement_unit", "value", "status")
    list_filter = ("performance_group", "measurement_unit", "status")
    search_fields = ("code", "name", "description")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(PerformanceGoal)
class PerformanceGoalAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "owner", "cycle_year", "goal_type", "weight", "data_source", "status")
    list_filter = ("cycle_year", "goal_type", "status")
    search_fields = ("code", "name", "description")
    filter_horizontal = ("assignment_positions", "assignment_employees")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(EmployeePerformanceGoalEntry)
class EmployeePerformanceGoalEntryAdmin(admin.ModelAdmin):
    list_display = ("employee", "performance_goal", "cycle_year", "final_score", "status")
    list_filter = ("cycle_year", "status")
    search_fields = ("employee__name", "performance_goal__code")
    raw_id_fields = ("employee", "performance_goal")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(PerformanceObjective)
class PerformanceObjectiveAdmin(admin.ModelAdmin):
    list_display = ("perf_code", "code", "performance_model", "performance_group")
    list_filter = ("performance_model", "performance_group", "status")
    search_fields = ("code", "perf_code", "objective")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


class KpiLevelGroupWeightInline(admin.TabularInline):
    model = KpiLevelGroupWeight
    extra = 0
    raw_id_fields = ("performance_group",)


@admin.register(KpiLevel)
class KpiLevelAdmin(admin.ModelAdmin):
    list_display = ("level_no", "code", "name", "shortname", "sort_order", "status")
    search_fields = ("code", "name", "shortname")
    list_filter = ("status",)
    ordering = ("sort_order", "level_no")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")
    inlines = [KpiLevelGroupWeightInline]


@admin.register(EmployeeLevelKpiMapping)
class EmployeeLevelKpiMappingAdmin(admin.ModelAdmin):
    list_display = ("employee_level", "kpi_level", "kpi_level_no", "status")
    list_filter = ("kpi_level", "status")
    search_fields = (
        "employee_level__name",
        "employee_level__code",
        "kpi_level__name",
        "kpi_level__code",
    )
    raw_id_fields = ("employee_level", "kpi_level")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")

    @admin.display(description="KPI level no.")
    def kpi_level_no(self, obj):
        return obj.kpi_level.level_no if obj.kpi_level_id else ""


class PaWeightModelWeightInline(admin.TabularInline):
    model = PaWeightModelWeight
    extra = 0
    raw_id_fields = ("performance_model",)


@admin.register(EmployeeLevelPaWeight)
class EmployeeLevelPaWeightAdmin(admin.ModelAdmin):
    list_display = ("employee_level", "status")
    list_filter = ("status", "employee_level")
    search_fields = ("employee_level__name", "employee_level__code")
    raw_id_fields = ("employee_level",)
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")
    inlines = [PaWeightModelWeightInline]


@admin.register(PaWeightModelWeight)
class PaWeightModelWeightAdmin(admin.ModelAdmin):
    list_display = ("pa_weight", "performance_model", "weight", "status")
    list_filter = ("performance_model", "status")
    search_fields = ("pa_weight__employee_level__name", "performance_model__code")
    raw_id_fields = ("pa_weight", "performance_model")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(KpiLevelGroupWeight)
class KpiLevelGroupWeightAdmin(admin.ModelAdmin):
    list_display = ("kpi_level", "performance_group", "bobot", "status")
    list_filter = ("kpi_level", "performance_group__performance_model", "status")
    search_fields = ("kpi_level__code", "performance_group__code")
    raw_id_fields = ("kpi_level", "performance_group")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


@admin.register(LevelObjectiveRule)
class LevelObjectiveRuleAdmin(admin.ModelAdmin):
    list_display = (
        "period_year",
        "site_code",
        "perf_code",
        "performance_model",
        "performance_group",
        "employee_level",
        "employee_title",
        "level_name",
    )
    list_filter = ("period_year", "performance_model", "status")
    search_fields = ("perf_code", "level_name", "external_rule_id")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")


class EmployeeKPILineInline(admin.TabularInline):
    model = EmployeeKPILine
    extra = 0
    raw_id_fields = ("performance_group", "performance_objective")


@admin.register(EmployeeKPIPeriod)
class EmployeeKPIPeriodAdmin(admin.ModelAdmin):
    list_display = ("employee", "year", "company_name", "status")
    list_filter = ("year", "status")
    search_fields = ("employee__name", "company_name")
    raw_id_fields = ("employee",)
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")
    inlines = [EmployeeKPILineInline]


@admin.register(EmployeeKPILine)
class EmployeeKPILineAdmin(admin.ModelAdmin):
    list_display = ("period", "line_no", "indicator", "weight", "performance_group")
    list_filter = ("period__year", "status")
    search_fields = ("indicator", "external_code")
    raw_id_fields = ("period", "performance_group", "performance_objective")
    readonly_fields = ("slug", "cat", "cby", "uat", "uby", "dat", "dby", "deleted")
