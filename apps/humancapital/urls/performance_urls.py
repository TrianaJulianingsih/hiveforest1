# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance URLs                                     ║
# ║  Type: URL Routing                                          ║
# ║  Purpose: URL routing for performance and KPI modules       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/urls/performance_urls.py           ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from django.urls import path
from django.views.generic import RedirectView

from apps.base.views.autocomplete_views import autocomplete_view
from apps.humancapital.models.employee_models import EmployeeLevel
from apps.humancapital.models.structure_models import Position
from apps.humancapital.models.performance_kpi_models import KpiLevel
from apps.humancapital.views import performance_views as views
from apps.humancapital.views.performance_level_views import (
    KpiLevelAjax,
    KpiLevelCreate,
    KpiLevelList,
    KpiLevelSoftDelete,
    KpiLevelUpdate,
    LevelMappingAjax,
    LevelMappingCreate,
    LevelMappingList,
    LevelMappingSoftDelete,
    LevelMappingUpdate,
    PaWeightAjax,
    PaWeightCreate,
    PaWeightList,
    PaWeightSoftDelete,
    PaWeightUpdate,
    kpi_level_batch_update,
    kpi_level_change_status,
    level_mapping_batch_update,
    level_mapping_change_status,
    pa_weight_batch_update,
    pa_weight_change_status,
)
from apps.humancapital.views.performance_master_views import (
    DataSourceAjax,
    DataSourceCreate,
    DataSourceList,
    DataSourceSoftDelete,
    DataSourceUpdate,
    GoalAjax,
    GoalCreate,
    GoalList,
    GoalSoftDelete,
    GoalUpdate,
    GroupAjax,
    GroupCreate,
    GroupList,
    GroupSoftDelete,
    GroupUpdate,
    ModelAjax,
    ModelCreate,
    ModelList,
    ModelSoftDelete,
    ModelUpdate,
    datasource_batch_update,
    datasource_change_status,
    goal_batch_update,
    goal_change_status,
    goal_import,
    goal_import_template,
    group_batch_update,
    group_change_status,
    model_batch_update,
    model_change_status,
)

app_name = "performance"

urlpatterns = [
    # HR home: every employee's KPI (employees are redirected to My KPI)
    path("kpi/", views.team, name="team"),
    path("kpi/my/", views.my_kpi, name="my_kpi"),
    path("kpi/dashboard/", views.team, name="dashboard"),
    path("kpi/import/", views.import_excel, name="import"),
    path("kpi/import-excel/", views.import_excel, name="import_excel"),
    path("kpi/copy-all/", views.copy_all, name="copy_all"),
    path("kpi/sheet/<int:pk>/export/", views.export_sheet, name="export_sheet"),
    path("kpi/sheet/<int:pk>/source/", views.source_file, name="source_file"),
    # Settings
    path("kpi/settings/", views.kpi_settings, name="settings"),
    path("kpi/settings/core-values/", views.core_values, name="core_values"),
    path("kpi/settings/templates/", views.template_list, name="template_list"),
    path("kpi/settings/templates/new/", views.template_edit, name="template_create"),
    path("kpi/settings/templates/<int:pk>/", views.template_edit, name="template_edit"),
    path(
        "kpi/position-autocomplete/",
        autocomplete_view(Position, search_fields=["name", "code"]).as_view(),
        name="position_autocomplete",
    ),
    # Periods Catalog & Individual Review
    path("kpi/periods/", views.period_list, name="period_list"),
    path("kpi/periods/add/", views.period_manual_create, name="period_manual_create"),
    path("kpi/periods/<int:pk>/edit/", views.period_manual_edit, name="period_manual_edit"),
    path("kpi/individual/", views.individual_view, name="individual"),
    path("kpi/spica-template/", RedirectView.as_view(pattern_name="performance:core_values")),
    # Performance model CRUD (organization-style UI)
    path("kpi/models/", ModelList.as_view(), name="model_list"),
    path("kpi/models/ajax/", ModelAjax.as_view(), name="model_ajax"),
    path("kpi/models/add/", ModelCreate.as_view(), name="model_create"),
    path("kpi/models/batch-update/", model_batch_update, name="model_batch_update"),
    path("kpi/models/<int:pk>/edit/", ModelUpdate.as_view(), name="model_edit"),
    path("kpi/models/<int:pk>/change-status/", model_change_status, name="model_change_status"),
    path("kpi/models/<int:pk>/soft-delete/", ModelSoftDelete.as_view(), name="model_delete"),
    # Performance group CRUD (organization-style UI)
    path("kpi/groups/", GroupList.as_view(), name="group_list"),
    path("kpi/groups/ajax/", GroupAjax.as_view(), name="group_ajax"),
    path("kpi/groups/add/", GroupCreate.as_view(), name="group_create"),
    path("kpi/groups/batch-update/", group_batch_update, name="group_batch_update"),
    path("kpi/groups/<int:pk>/edit/", GroupUpdate.as_view(), name="group_edit"),
    path("kpi/groups/<int:pk>/change-status/", group_change_status, name="group_change_status"),
    path("kpi/groups/<int:pk>/soft-delete/", GroupSoftDelete.as_view(), name="group_delete"),
    # Performance data source CRUD
    path("kpi/data-sources/", DataSourceList.as_view(), name="datasource_list"),
    path("kpi/data-sources/ajax/", DataSourceAjax.as_view(), name="datasource_ajax"),
    path("kpi/data-sources/add/", DataSourceCreate.as_view(), name="datasource_create"),
    path("kpi/data-sources/batch-update/", datasource_batch_update, name="datasource_batch_update"),
    path("kpi/data-sources/<int:pk>/edit/", DataSourceUpdate.as_view(), name="datasource_edit"),
    path("kpi/data-sources/<int:pk>/change-status/", datasource_change_status, name="datasource_change_status"),
    path("kpi/data-sources/<int:pk>/soft-delete/", DataSourceSoftDelete.as_view(), name="datasource_delete"),
    # Performance goal CRUD
    path("kpi/goals/", GoalList.as_view(), name="goal_list"),
    path("kpi/goals/ajax/", GoalAjax.as_view(), name="goal_ajax"),
    path("kpi/goals/add/", GoalCreate.as_view(), name="goal_create"),
    path("kpi/goals/batch-update/", goal_batch_update, name="goal_batch_update"),
    path("kpi/goals/import-template/", goal_import_template, name="goal_import_template"),
    path("kpi/goals/import/", goal_import, name="goal_import"),
    path("kpi/goals/<int:pk>/edit/", GoalUpdate.as_view(), name="goal_edit"),
    path("kpi/goals/<int:pk>/change-status/", goal_change_status, name="goal_change_status"),
    path("kpi/goals/<int:pk>/soft-delete/", GoalSoftDelete.as_view(), name="goal_delete"),
    # KPI Level CRUD
    path("kpi/kpi-levels/", KpiLevelList.as_view(), name="kpi_level_list"),
    path("kpi/kpi-levels/ajax/", KpiLevelAjax.as_view(), name="kpi_level_ajax"),
    path("kpi/kpi-levels/add/", KpiLevelCreate.as_view(), name="kpi_level_create"),
    path("kpi/kpi-levels/batch-update/", kpi_level_batch_update, name="kpi_level_batch_update"),
    path("kpi/kpi-levels/<int:pk>/edit/", KpiLevelUpdate.as_view(), name="kpi_level_edit"),
    path("kpi/kpi-levels/<int:pk>/change-status/", kpi_level_change_status, name="kpi_level_change_status"),
    path("kpi/kpi-levels/<int:pk>/soft-delete/", KpiLevelSoftDelete.as_view(), name="kpi_level_delete"),
    # Employee Level → KPI Level mapping
    path("kpi/level-mapping/", LevelMappingList.as_view(), name="level_mapping_list"),
    path("kpi/level-mapping/ajax/", LevelMappingAjax.as_view(), name="level_mapping_ajax"),
    path("kpi/level-mapping/add/", LevelMappingCreate.as_view(), name="level_mapping_create"),
    path("kpi/level-mapping/batch-update/", level_mapping_batch_update, name="level_mapping_batch_update"),
    path("kpi/level-mapping/<int:pk>/edit/", LevelMappingUpdate.as_view(), name="level_mapping_edit"),
    path("kpi/level-mapping/<int:pk>/change-status/", level_mapping_change_status, name="level_mapping_change_status"),
    path("kpi/level-mapping/<int:pk>/soft-delete/", LevelMappingSoftDelete.as_view(), name="level_mapping_delete"),
    # PA Overall Weight (KPI vs SPICA)
    path("kpi/pa-weights/", PaWeightList.as_view(), name="pa_weight_list"),
    path("kpi/pa-weights/ajax/", PaWeightAjax.as_view(), name="pa_weight_ajax"),
    path("kpi/pa-weights/add/", PaWeightCreate.as_view(), name="pa_weight_create"),
    path("kpi/pa-weights/batch-update/", pa_weight_batch_update, name="pa_weight_batch_update"),
    path("kpi/pa-weights/<int:pk>/edit/", PaWeightUpdate.as_view(), name="pa_weight_edit"),
    path("kpi/pa-weights/<int:pk>/change-status/", pa_weight_change_status, name="pa_weight_change_status"),
    path("kpi/pa-weights/<int:pk>/soft-delete/", PaWeightSoftDelete.as_view(), name="pa_weight_delete"),
    # Autocomplete
    path("kpi/kpi-level-autocomplete/", autocomplete_view(KpiLevel).as_view(), name="kpi_level_autocomplete"),
    path(
        "kpi/employee-level-autocomplete/",
        autocomplete_view(EmployeeLevel, search_fields=["name", "code"]).as_view(),
        name="employee_level_autocomplete",
    ),
    # Legacy aliases
    path("kpi/model/new/", ModelCreate.as_view(), name="model_create_legacy"),
    path("kpi/group/new/", GroupCreate.as_view(), name="group_create_legacy"),
]
