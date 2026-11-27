# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Master Views                             ║
# ║  Type: View                                                 ║
# ║  Purpose: Views for Models, Groups, Data Sources, and Goals ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/views/performance_master_views.py  ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
import datetime
import json
from copy import deepcopy

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import OperationalError, ProgrammingError
from django.db.models import Case, CharField, Value, When
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateformat import format as date_format
from django.utils.translation import gettext_lazy as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.mixins import BatchFieldMixin
from apps.base.models.utils_models import get_nested_attr, toggle_status
from apps.base.views.generic_views import GenericListView, SoftDelete
from apps.humancapital.forms.performance_forms import (
    PerformanceDataSourceForm,
    PerformanceGoalForm,
    PerformanceGroupForm,
    PerformanceModelForm,
    performance_group_choice_label,
)
from apps.humancapital.models.performance_kpi_models import (
    PerformanceDataSource,
    PerformanceGoal,
    PerformanceGroup,
    PerformanceModel,
)
from apps.humancapital.performance_utils import owner_employee_label, resolve_owner_employee
from apps.humancapital.services.performance_goal_import_services import (
    build_goal_import_workbook,
    import_performance_goals,
)

PH = "Use | splitter"
STATUS_OPTS = [
    {"value": "", "label": "All"},
    {"value": "Active", "label": "Active"},
    {"value": "Inactive", "label": "Inactive"},
    {"value": "__blank__", "label": "Not Set"},
]


def _model_filter_options():
    opts = [{"value": "", "label": "All"}]
    try:
        opts += [
            {"value": m.code, "label": f"{m.code} - {m.name}"}
            for m in PerformanceModel.objects.filter(deleted=False, status=1).order_by("code")
        ]
    except (ProgrammingError, OperationalError):
        pass
    opts.append({"value": "__blank__", "label": "Not Set"})
    return opts


def _group_filter_options():
    opts = [{"value": "", "label": "All"}]
    try:
        opts += [
            {"value": g.code, "label": performance_group_choice_label(g)}
            for g in PerformanceGroup.objects.filter(deleted=False, status=1)
            .select_related("performance_model")
            .order_by("performance_model__code", "sort_order", "code")
        ]
    except (ProgrammingError, OperationalError):
        pass
    opts.append({"value": "__blank__", "label": "Not Set"})
    return opts


def _with_runtime_filter_options(columns):
    resolved_columns = deepcopy(columns)
    for column in resolved_columns:
        name = column.get("name")
        if name == "performance_model__code":
            column["options"] = _model_filter_options()
        elif name == "performance_group__code":
            column["options"] = _group_filter_options()
    return resolved_columns


MEASUREMENT_UNIT_OPTS = [
    {"value": "", "label": "All"},
    {"value": "percent", "label": "%"},
    {"value": "number", "label": "Number"},
    {"value": "rupiah", "label": "Rupiah"},
    {"value": "__blank__", "label": "Not Set"},
]

GOAL_TYPE_OPTS = [
    {"value": "", "label": "All"},
    {"value": "custom", "label": "Custom"},
    {"value": "fixed", "label": "Fixed"},
    {"value": "__blank__", "label": "Not Set"},
]


# ── Performance Model ────────────────────────────────────────────────────────

class ModelThis:
    namespace = "performance"
    module = "model"
    model = PerformanceModel
    model_lower = "performancemodel"
    form_class = PerformanceModelForm
    form_template = "performance/model/performancemodel_form.html"
    url_list = "performance:model_list"
    url_edit = "performance:model_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "code", "label": "Code", "field": "code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "name", "label": "Name", "field": "name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "initial", "label": "Initial", "field": "initial", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 5, "name": "shortname", "label": "Shortname", "field": "shortname", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 6, "name": "description", "label": "Description", "field": "description", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 7, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class ModelList(BatchFieldMixin, GenericListView):
    model = ModelThis.model
    columns = ModelThis.columns
    batch_fields = BatchFieldMixin.batch_fields

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "columns": self.columns,
            "vis_col": [col["label"] for col in self.columns],
            "page_title": "HiveForest | Performance Models",
            "card_title": "Performance Models List",
            "add_url": reverse_lazy("performance:model_create"),
            "custom_js": "custom/js/performancemodel_list.js",
            "table_id": "performancemodel_table",
            "tbody_id": "performancemodel-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class ModelAjax(AjaxDatatable):
    model = ModelThis.model
    default_order_column = 2
    default_order_dir = "asc"
    annotate = {
        "status_label": Case(
            When(status=1, then=Value("Active")),
            When(status=0, then=Value("Inactive")),
            default=Value(""),
            output_field=CharField(),
        )
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = ModelList.columns
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        row = {}
        for col in self.columns:
            field = col["field"]
            key = col.get("name", field)
            try:
                value = get_nested_attr(obj, field, "")
            except Exception:
                value = ""
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, "Y-m-d")
            elif hasattr(obj, f"get_{field}_display"):
                value = getattr(obj, f"get_{field}_display")()
            row[key] = str(value) if value is not None else ""
        return row


class ModelCreate(LoginRequiredMixin, CreateView):
    model = ModelThis.model
    form_class = ModelThis.form_class
    template_name = ModelThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(ModelThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Performance model created successfully."))
        return super().form_valid(form)


class ModelUpdate(LoginRequiredMixin, UpdateView):
    model = ModelThis.model
    form_class = ModelThis.form_class
    template_name = ModelThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(ModelThis.url_list)

    def get_queryset(self):
        return ModelThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["performancemodel"] = self.object
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Performance model saved successfully."))
        return super().form_valid(form)


class ModelSoftDelete(SoftDelete):
    model = ModelThis.model
    namespace = ModelThis.namespace
    url_list = ModelThis.url_list


@login_required
@csrf_exempt
def model_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    updated_count = 0
    if field == "status":
        status_map = {"Active": 1, "Inactive": 0}
        if value not in status_map:
            return JsonResponse({"error": "Invalid status"}, status=400)
        for obj_id in ids:
            try:
                obj = ModelThis.model.objects.get(id=obj_id, deleted=False)
                obj.status = status_map[value]
                obj.uat = timezone.now()
                obj.uby = request.user
                obj.save()
                updated_count += 1
            except ModelThis.model.DoesNotExist:
                continue
    return JsonResponse({"updated": updated_count})


@login_required
@require_POST
def model_change_status(request, pk):
    obj = get_object_or_404(ModelThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    messages.success(request, f"Performance model '{obj.name or obj.code}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(ModelThis.url_edit, args=[obj.pk]))


# ── Performance Group ────────────────────────────────────────────────────────

class GroupThis:
    namespace = "performance"
    module = "group"
    model = PerformanceGroup
    model_lower = "performancegroup"
    form_class = PerformanceGroupForm
    form_template = "performance/group/performancegroup_form.html"
    url_list = "performance:group_list"
    url_edit = "performance:group_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "code", "label": "Code", "field": "code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "name", "label": "Name", "field": "name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "description", "label": "Description", "field": "description", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 5, "name": "performance_model__code", "label": "Model", "field": "performance_model__code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains", "options": []},
        {"index": 6, "name": "sort_order", "label": "Order", "field": "sort_order", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 7, "name": "initial", "label": "Initial", "field": "initial", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 8, "name": "shortname", "label": "Shortname", "field": "shortname", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 9, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class GroupList(BatchFieldMixin, GenericListView):
    model = GroupThis.model
    columns = GroupThis.columns
    batch_fields = BatchFieldMixin.batch_fields

    def get_columns(self):
        return _with_runtime_filter_options(GroupThis.columns)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        columns = self.get_columns()
        context.update({
            "columns": columns,
            "vis_col": [col["label"] for col in columns],
            "page_title": "HiveForest | Performance Groups",
            "card_title": "Performance Groups List",
            "add_url": reverse_lazy("performance:group_create"),
            "custom_js": "custom/js/performancegroup_list.js",
            "table_id": "performancegroup_table",
            "tbody_id": "performancegroup-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class GroupAjax(AjaxDatatable):
    model = GroupThis.model
    default_order_column = 2
    default_order_dir = "asc"
    select = ["performance_model"]
    annotate = {
        "status_label": Case(
            When(status=1, then=Value("Active")),
            When(status=0, then=Value("Inactive")),
            default=Value(""),
            output_field=CharField(),
        )
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = _with_runtime_filter_options(GroupThis.columns)
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        row = {}
        for col in self.columns:
            field = col["field"]
            key = col.get("name", field)
            try:
                value = get_nested_attr(obj, field, "")
            except Exception:
                value = ""
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, "Y-m-d")
            elif hasattr(obj, f"get_{field}_display"):
                value = getattr(obj, f"get_{field}_display")()
            row[key] = str(value) if value is not None else ""
        return row


class GroupCreate(LoginRequiredMixin, CreateView):
    model = GroupThis.model
    form_class = GroupThis.form_class
    template_name = GroupThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(GroupThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Performance group created successfully."))
        return super().form_valid(form)


class GroupUpdate(LoginRequiredMixin, UpdateView):
    model = GroupThis.model
    form_class = GroupThis.form_class
    template_name = GroupThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(GroupThis.url_list)

    def get_queryset(self):
        return GroupThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["performancegroup"] = self.object
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Performance group saved successfully."))
        return super().form_valid(form)


class GroupSoftDelete(SoftDelete):
    model = GroupThis.model
    namespace = GroupThis.namespace
    url_list = GroupThis.url_list


@login_required
@csrf_exempt
def group_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    updated_count = 0
    if field == "status":
        status_map = {"Active": 1, "Inactive": 0}
        if value not in status_map:
            return JsonResponse({"error": "Invalid status"}, status=400)
        for obj_id in ids:
            try:
                obj = GroupThis.model.objects.get(id=obj_id, deleted=False)
                obj.status = status_map[value]
                obj.uat = timezone.now()
                obj.uby = request.user
                obj.save()
                updated_count += 1
            except GroupThis.model.DoesNotExist:
                continue
    return JsonResponse({"updated": updated_count})


@login_required
@require_POST
def group_change_status(request, pk):
    obj = get_object_or_404(GroupThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    messages.success(request, f"Performance group '{obj.name or obj.code}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(GroupThis.url_edit, args=[obj.pk]))


# ── Performance Data Source ────────────────────────────────────────────────────

class DataSourceThis:
    namespace = "performance"
    module = "datasource"
    model = PerformanceDataSource
    model_lower = "performancedatasource"
    form_class = PerformanceDataSourceForm
    form_template = "performance/datasource/performancedatasource_form.html"
    url_list = "performance:datasource_list"
    url_edit = "performance:datasource_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "code", "label": "Code", "field": "code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "name", "label": "Name", "field": "name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "description", "label": "Description", "field": "description", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 5, "name": "performance_group__code", "label": "Group", "field": "performance_group__code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains", "options": []},
        {"index": 6, "name": "measurement_unit", "label": "Unit", "field": "measurement_unit", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": MEASUREMENT_UNIT_OPTS},
        {"index": 7, "name": "value", "label": "Value", "field": "value", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 8, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class DataSourceList(BatchFieldMixin, GenericListView):
    model = DataSourceThis.model
    columns = DataSourceThis.columns
    batch_fields = BatchFieldMixin.batch_fields

    def get_columns(self):
        return _with_runtime_filter_options(DataSourceThis.columns)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        columns = self.get_columns()
        context.update({
            "columns": columns,
            "vis_col": [col["label"] for col in columns],
            "page_title": "HiveForest | Performance Data Sources",
            "card_title": "Performance Data Sources List",
            "add_url": reverse_lazy("performance:datasource_create"),
            "custom_js": "custom/js/performancedatasource_list.js",
            "table_id": "performancedatasource_table",
            "tbody_id": "performancedatasource-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class DataSourceAjax(AjaxDatatable):
    model = DataSourceThis.model
    default_order_column = 2
    default_order_dir = "asc"
    select = ["performance_group", "performance_group__performance_model"]
    annotate = {
        "status_label": Case(
            When(status=1, then=Value("Active")),
            When(status=0, then=Value("Inactive")),
            default=Value(""),
            output_field=CharField(),
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = _with_runtime_filter_options(DataSourceThis.columns)
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        row = {}
        for col in self.columns:
            field = col["field"]
            key = col.get("name", field)
            try:
                value = get_nested_attr(obj, field, "")
            except Exception:
                value = ""
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, "Y-m-d")
            elif hasattr(obj, f"get_{field}_display"):
                value = getattr(obj, f"get_{field}_display")()
            row[key] = str(value) if value is not None else ""
        return row


class DataSourceCreate(LoginRequiredMixin, CreateView):
    model = DataSourceThis.model
    form_class = DataSourceThis.form_class
    template_name = DataSourceThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(DataSourceThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Performance data source created successfully."))
        return super().form_valid(form)


class DataSourceUpdate(LoginRequiredMixin, UpdateView):
    model = DataSourceThis.model
    form_class = DataSourceThis.form_class
    template_name = DataSourceThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(DataSourceThis.url_list)

    def get_queryset(self):
        return DataSourceThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["performancedatasource"] = self.object
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Performance data source saved successfully."))
        return super().form_valid(form)


class DataSourceSoftDelete(SoftDelete):
    model = DataSourceThis.model
    namespace = DataSourceThis.namespace
    url_list = DataSourceThis.url_list


@login_required
@csrf_exempt
def datasource_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    updated_count = 0
    if field == "status":
        status_map = {"Active": 1, "Inactive": 0}
        if value not in status_map:
            return JsonResponse({"error": "Invalid status"}, status=400)
        for obj_id in ids:
            try:
                obj = DataSourceThis.model.objects.get(id=obj_id, deleted=False)
                obj.status = status_map[value]
                obj.uat = timezone.now()
                obj.uby = request.user
                obj.save()
                updated_count += 1
            except DataSourceThis.model.DoesNotExist:
                continue
    return JsonResponse({"updated": updated_count})


@login_required
@require_POST
def datasource_change_status(request, pk):
    obj = get_object_or_404(DataSourceThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    messages.success(request, f"Performance data source '{obj.name or obj.code}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(DataSourceThis.url_edit, args=[obj.pk]))


# ── Performance Goal ───────────────────────────────────────────────────────────

class GoalThis:
    namespace = "performance"
    module = "goal"
    model = PerformanceGoal
    model_lower = "performancegoal"
    form_class = PerformanceGoalForm
    form_template = "performance/goal/performancegoal_form.html"
    url_list = "performance:goal_list"
    url_edit = "performance:goal_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "code", "label": "KPI ID", "field": "code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "name", "label": "Key Performance Indicator", "field": "name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "performance_group__code", "label": "Group", "field": "performance_group__code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains", "options": []},
        {"index": 5, "name": "owner__name", "label": "Owner", "field": "owner__name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 6, "name": "cycle_year", "label": "Year", "field": "cycle_year", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 7, "name": "weight", "label": "Weight", "field": "weight", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 8, "name": "data_source__code", "label": "Data source", "field": "data_source__code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 9, "name": "goal_type", "label": "Type", "field": "goal_type_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": GOAL_TYPE_OPTS},
        {"index": 10, "name": "measurement_unit", "label": "Unit", "field": "measurement_unit", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": MEASUREMENT_UNIT_OPTS},
        {"index": 11, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class GoalList(BatchFieldMixin, GenericListView):
    model = GoalThis.model
    columns = GoalThis.columns
    batch_fields = BatchFieldMixin.batch_fields
    template_name = "performance/goal/performancegoal_list.html"

    def get_columns(self):
        return _with_runtime_filter_options(GoalThis.columns)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        columns = self.get_columns()
        context.update({
            "columns": columns,
            "vis_col": [col["label"] for col in columns],
            "page_title": "HiveForest | Performance Goals",
            "card_title": "Performance Goals List",
            "add_url": reverse_lazy("performance:goal_create"),
            "import_template_url": reverse_lazy("performance:goal_import_template"),
            "import_url": reverse_lazy("performance:goal_import"),
            "custom_js": "custom/js/performancegoal_list.js",
            "table_id": "performancegoal_table",
            "tbody_id": "performancegoal-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class GoalAjax(AjaxDatatable):
    model = GoalThis.model
    default_order_column = 2
    default_order_dir = "asc"
    select = ["owner", "data_source", "data_source__performance_group", "performance_group", "performance_group__performance_model"]
    prefetch = ["assignment_positions", "assignment_employees"]
    annotate = {
        "status_label": Case(
            When(status=1, then=Value("Active")),
            When(status=0, then=Value("Inactive")),
            default=Value(""),
            output_field=CharField(),
        ),
        "goal_type_label": Case(
            When(goal_type="custom", then=Value("Custom")),
            When(goal_type="fixed", then=Value("Fixed")),
            default=Value(""),
            output_field=CharField(),
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = _with_runtime_filter_options(GoalThis.columns)
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        row = {}
        for col in self.columns:
            field = col["field"]
            key = col.get("name", field)
            try:
                value = get_nested_attr(obj, field, "")
            except Exception:
                value = ""
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, "Y-m-d")
            elif hasattr(obj, f"get_{field}_display"):
                value = getattr(obj, f"get_{field}_display")()
            if field == "weight":
                value = obj.weight_percent_display
            row[key] = str(value) if value is not None else ""
        return row


class GoalCreate(LoginRequiredMixin, CreateView):
    model = GoalThis.model
    form_class = GoalThis.form_class
    template_name = GoalThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(GoalThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        owner = resolve_owner_employee(self.request.user)
        context["goal_owner"] = owner
        context["goal_owner_label"] = owner_employee_label(owner)
        return context

    def form_valid(self, form):
        owner = resolve_owner_employee(self.request.user)
        if not owner:
            form.add_error(
                None,
                _(
                    "No employee record found for your account. "
                    "Link your user profile to a person in Admin, or use an employee code "
                    "as your username / email prefix."
                ),
            )
            return self.form_invalid(form)
        form.instance.owner = owner
        messages.success(self.request, _("Performance goal created successfully."))
        return super().form_valid(form)


class GoalUpdate(LoginRequiredMixin, UpdateView):
    model = GoalThis.model
    form_class = GoalThis.form_class
    template_name = GoalThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(GoalThis.url_list)

    def get_queryset(self):
        return GoalThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["performancegoal"] = self.object
        context["goal_owner_label"] = owner_employee_label(self.object.owner)
        return context

    def form_valid(self, form):
        form.instance.owner = self.object.owner
        messages.success(self.request, _("Performance goal saved successfully."))
        return super().form_valid(form)


class GoalSoftDelete(SoftDelete):
    model = GoalThis.model
    namespace = GoalThis.namespace
    url_list = GoalThis.url_list


@login_required
@csrf_exempt
def goal_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    updated_count = 0
    if field == "status":
        status_map = {"Active": 1, "Inactive": 0}
        if value not in status_map:
            return JsonResponse({"error": "Invalid status"}, status=400)
        for obj_id in ids:
            try:
                obj = GoalThis.model.objects.get(id=obj_id, deleted=False)
                obj.status = status_map[value]
                obj.uat = timezone.now()
                obj.uby = request.user
                obj.save()
                updated_count += 1
            except GoalThis.model.DoesNotExist:
                continue
    return JsonResponse({"updated": updated_count})


@login_required
@require_POST
def goal_change_status(request, pk):
    obj = get_object_or_404(GoalThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    messages.success(request, f"Performance goal '{obj.name or obj.code}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(GoalThis.url_edit, args=[obj.pk]))


@login_required
def goal_import_template(request):
    content = build_goal_import_workbook()
    response = HttpResponse(
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="performance_goals_import_template.xlsx"'
    return response


@login_required
@require_POST
def goal_import(request):
    owner = resolve_owner_employee(request.user)
    if not owner:
        messages.error(
            request,
            _("No employee record found for your account. Link your user profile before importing goals."),
        )
        return redirect("performance:goal_list")

    uploaded = request.FILES.get("file")
    if not uploaded:
        messages.error(request, _("Please select an Excel file to import."))
        return redirect("performance:goal_list")

    if not uploaded.name.lower().endswith((".xlsx", ".xlsm")):
        messages.error(request, _("Please upload an .xlsx file (use the downloaded template)."))
        return redirect("performance:goal_list")

    update_existing = request.POST.get("update_existing") == "on"
    result = import_performance_goals(
        uploaded,
        owner=owner,
        user=request.user,
        update_existing=update_existing,
    )

    for msg in result.messages[:20]:
        messages.info(request, msg)
    for err in result.errors[:30]:
        messages.error(request, err)

    if result.ok and (result.created or result.updated):
        messages.success(
            request,
            _("Goals imported: %(created)s created, %(updated)s updated.")
            % {"created": result.created, "updated": result.updated},
        )
    elif result.errors:
        messages.warning(request, _("Import completed with errors."))

    return redirect("performance:goal_list")
