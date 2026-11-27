# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Level Views                              ║
# ║  Type: View                                                 ║
# ║  Purpose: Views for KPI Levels, Mappings, and PA Weights    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/views/performance_level_views.py   ║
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
from django.db.models import Case, CharField, Count, Q, Value, When
from django.http import JsonResponse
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
    EmployeeLevelKpiMappingForm,
    EmployeeLevelPaWeightForm,
    KpiLevelForm,
)
from apps.humancapital.models.performance_kpi_models import (
    EmployeeLevelKpiMapping,
    EmployeeLevelPaWeight,
    KpiLevel,
    PaWeightModelWeight,
)
from apps.humancapital.performance_utils import (
    get_kpi_level_weight_rows,
    get_pa_weight_model_rows,
    save_kpi_level_group_weights,
    save_pa_weight_model_weights,
)

PH = "Use | splitter"
STATUS_OPTS = [
    {"value": "", "label": "All"},
    {"value": "Active", "label": "Active"},
    {"value": "Inactive", "label": "Inactive"},
    {"value": "__blank__", "label": "Not Set"},
]


def _kpi_level_filter_options():
    opts = [{"value": "", "label": "All"}]
    try:
        opts += [
            {"value": level.code, "label": f"{level.code} - {level.name}"}
            for level in KpiLevel.objects.filter(deleted=False, status=1).order_by("sort_order", "level_no")
        ]
    except (ProgrammingError, OperationalError):
        pass
    opts.append({"value": "__blank__", "label": "Not Set"})
    return opts


def _with_kpi_level_filter_options(columns):
    resolved_columns = deepcopy(columns)
    for column in resolved_columns:
        if column.get("name") == "kpi_level__code":
            column["options"] = _kpi_level_filter_options()
            break
    return resolved_columns


def _status_annotate():
    return {
        "status_label": Case(
            When(status=1, then=Value("Active")),
            When(status=0, then=Value("Inactive")),
            default=Value(""),
            output_field=CharField(),
        )
    }


def _format_datatable_row(obj, columns):
    row = {}
    for col in columns:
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


def _batch_status_update(model, ids, value, user):
    status_map = {"Active": 1, "Inactive": 0}
    if value not in status_map:
        return None, "Invalid status"
    updated = 0
    for obj_id in ids:
        try:
            obj = model.objects.get(id=obj_id, deleted=False)
            obj.status = status_map[value]
            obj.uat = timezone.now()
            obj.uby = user
            obj.save()
            updated += 1
        except model.DoesNotExist:
            continue
    return updated, None


# ── KPI Level ────────────────────────────────────────────────────────────────

class KpiLevelThis:
    namespace = "performance"
    module = "kpi-level"
    model = KpiLevel
    model_lower = "kpilevel"
    form_class = KpiLevelForm
    form_template = "performance/kpi_level/kpilevel_form.html"
    url_list = "performance:kpi_level_list"
    url_edit = "performance:kpi_level_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "code", "label": "Code", "field": "code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "name", "label": "Name", "field": "name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "level_no", "label": "Level No.", "field": "level_no", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 5, "name": "mapping_count", "label": "Employee Levels", "field": "mapping_count", "type": "text", "placeholder": PH, "searchable": False},
        {"index": 6, "name": "sort_order", "label": "Order", "field": "sort_order", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 7, "name": "shortname", "label": "Shortname", "field": "shortname", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 8, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class KpiLevelList(BatchFieldMixin, GenericListView):
    model = KpiLevelThis.model
    columns = KpiLevelThis.columns
    batch_fields = BatchFieldMixin.batch_fields

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "columns": self.columns,
            "vis_col": [col["label"] for col in self.columns],
            "page_title": "HiveForest | KPI Levels",
            "card_title": "KPI Levels List",
            "add_url": reverse_lazy("performance:kpi_level_create"),
            "custom_js": "custom/js/kpilevel_list.js",
            "table_id": "kpilevel_table",
            "tbody_id": "kpilevel-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class KpiLevelAjax(AjaxDatatable):
    model = KpiLevelThis.model
    default_order_column = 2
    default_order_dir = "asc"
    annotate = {
        **_status_annotate(),
        "mapping_count": Count(
            "employee_level_mappings",
            filter=Q(employee_level_mappings__deleted=False),
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = KpiLevelList.columns
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        return _format_datatable_row(obj, self.columns)


class KpiLevelCreate(LoginRequiredMixin, CreateView):
    model = KpiLevelThis.model
    form_class = KpiLevelThis.form_class
    template_name = KpiLevelThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(KpiLevelThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        context["weight_rows"] = get_kpi_level_weight_rows()
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        save_kpi_level_group_weights(self.object, self.request.POST, self.request.user)
        messages.success(self.request, _("KPI level created successfully."))
        return response


class KpiLevelUpdate(LoginRequiredMixin, UpdateView):
    model = KpiLevelThis.model
    form_class = KpiLevelThis.form_class
    template_name = KpiLevelThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(KpiLevelThis.url_list)

    def get_queryset(self):
        return KpiLevelThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["kpilevel"] = self.object
        context["weight_rows"] = get_kpi_level_weight_rows(self.object)
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        save_kpi_level_group_weights(self.object, self.request.POST, self.request.user)
        messages.success(self.request, _("KPI level saved successfully."))
        return response


class KpiLevelSoftDelete(SoftDelete):
    model = KpiLevelThis.model
    namespace = KpiLevelThis.namespace
    url_list = KpiLevelThis.url_list


@login_required
@csrf_exempt
def kpi_level_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    if field != "status":
        return JsonResponse({"error": "Unsupported field"}, status=400)
    updated, err = _batch_status_update(KpiLevelThis.model, ids, value, request.user)
    if err:
        return JsonResponse({"error": err}, status=400)
    return JsonResponse({"updated": updated})


@login_required
@require_POST
def kpi_level_change_status(request, pk):
    obj = get_object_or_404(KpiLevelThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    messages.success(request, f"KPI level '{obj.name or obj.code}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(KpiLevelThis.url_edit, args=[obj.pk]))


# ── Employee Level → KPI Level Mapping ───────────────────────────────────────

class LevelMappingThis:
    namespace = "performance"
    module = "level-mapping"
    model = EmployeeLevelKpiMapping
    model_lower = "employeelevelkpimapping"
    form_class = EmployeeLevelKpiMappingForm
    form_template = "performance/level_mapping/levelmapping_form.html"
    url_list = "performance:level_mapping_list"
    url_edit = "performance:level_mapping_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "employee_level__code", "label": "Emp. Level Code", "field": "employee_level__code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "employee_level__name", "label": "Employee Level", "field": "employee_level__name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "kpi_level__code", "label": "KPI Level", "field": "kpi_level__code", "type": "dropdown", "placeholder": PH, "searchable": True, "lookup": "iexact", "options": []},
        {"index": 5, "name": "kpi_level__level_no", "label": "KPI Level No.", "field": "kpi_level__level_no", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 6, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class LevelMappingList(BatchFieldMixin, GenericListView):
    model = LevelMappingThis.model
    columns = LevelMappingThis.columns
    batch_fields = BatchFieldMixin.batch_fields

    def get_columns(self):
        return _with_kpi_level_filter_options(LevelMappingThis.columns)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        columns = self.get_columns()
        context.update({
            "columns": columns,
            "vis_col": [col["label"] for col in columns],
            "page_title": "HiveForest | Level Mapping",
            "card_title": "Employee Level → KPI Level Mapping",
            "add_url": reverse_lazy("performance:level_mapping_create"),
            "custom_js": "custom/js/levelmapping_list.js",
            "table_id": "levelmapping_table",
            "tbody_id": "levelmapping-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class LevelMappingAjax(AjaxDatatable):
    model = LevelMappingThis.model
    default_order_column = 3
    default_order_dir = "asc"
    select = ["employee_level", "kpi_level"]
    annotate = _status_annotate()

    def dispatch(self, request, *args, **kwargs):
        self.columns = _with_kpi_level_filter_options(LevelMappingThis.columns)
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        return _format_datatable_row(obj, self.columns)


class LevelMappingCreate(LoginRequiredMixin, CreateView):
    model = LevelMappingThis.model
    form_class = LevelMappingThis.form_class
    template_name = LevelMappingThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(LevelMappingThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        return context

    def form_valid(self, form):
        emp = form.cleaned_data["employee_level"]
        kpi = form.cleaned_data["kpi_level"]
        form.instance.name = f"{emp.name} → {kpi.name}"
        messages.success(self.request, _("Level mapping created successfully."))
        return super().form_valid(form)


class LevelMappingUpdate(LoginRequiredMixin, UpdateView):
    model = LevelMappingThis.model
    form_class = LevelMappingThis.form_class
    template_name = LevelMappingThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(LevelMappingThis.url_list)

    def get_queryset(self):
        return LevelMappingThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["levelmapping"] = self.object
        return context

    def form_valid(self, form):
        emp = form.cleaned_data["employee_level"]
        kpi = form.cleaned_data["kpi_level"]
        form.instance.name = f"{emp.name} → {kpi.name}"
        messages.success(self.request, _("Level mapping saved successfully."))
        return super().form_valid(form)


class LevelMappingSoftDelete(SoftDelete):
    model = LevelMappingThis.model
    namespace = LevelMappingThis.namespace
    url_list = LevelMappingThis.url_list


@login_required
@csrf_exempt
def level_mapping_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    if field != "status":
        return JsonResponse({"error": "Unsupported field"}, status=400)
    updated, err = _batch_status_update(LevelMappingThis.model, ids, value, request.user)
    if err:
        return JsonResponse({"error": err}, status=400)
    return JsonResponse({"updated": updated})


@login_required
@require_POST
def level_mapping_change_status(request, pk):
    obj = get_object_or_404(LevelMappingThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    label_name = obj.employee_level.name if obj.employee_level_id else str(obj)
    messages.success(request, f"Level mapping '{label_name}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(LevelMappingThis.url_edit, args=[obj.pk]))


# ── PA Overall Weight (KPI vs SPICA) ─────────────────────────────────────────

class PaWeightThis:
    namespace = "performance"
    module = "pa-weight"
    model = EmployeeLevelPaWeight
    model_lower = "employeelevelpaweight"
    form_class = EmployeeLevelPaWeightForm
    form_template = "performance/pa_weight/paweight_form.html"
    url_list = "performance:pa_weight_list"
    url_edit = "performance:pa_weight_edit"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "employee_level__code", "label": "Emp. Level Code", "field": "employee_level__code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "employee_level__name", "label": "Employee Level", "field": "employee_level__name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "weights_summary", "label": "Model Weights", "field": "weights_summary", "type": "text", "placeholder": PH, "searchable": False},
        {"index": 5, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class PaWeightList(BatchFieldMixin, GenericListView):
    model = PaWeightThis.model
    columns = PaWeightThis.columns
    batch_fields = BatchFieldMixin.batch_fields

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({
            "columns": self.columns,
            "vis_col": [col["label"] for col in self.columns],
            "page_title": "HiveForest | PA Overall Weights",
            "card_title": "PA Overall Weights (KPI vs SPICA)",
            "add_url": reverse_lazy("performance:pa_weight_create"),
            "custom_js": "custom/js/paweight_list.js",
            "table_id": "paweight_table",
            "tbody_id": "paweight-list-body",
            "batch_fields": self.batch_fields,
        })
        return context


class PaWeightAjax(AjaxDatatable):
    model = PaWeightThis.model
    default_order_column = 3
    default_order_dir = "asc"
    select = ["employee_level"]
    prefetch = ["model_weights", "model_weights__performance_model"]
    annotate = _status_annotate()

    def dispatch(self, request, *args, **kwargs):
        self.columns = PaWeightList.columns
        return super().dispatch(request, *args, **kwargs)

    def format_row(self, obj):
        row = _format_datatable_row(obj, self.columns)
        parts = [
            f"{mw.performance_model.code} {mw.weight:g}%"
            for mw in obj.model_weights.all()
            if not mw.deleted and mw.status == 1 and mw.performance_model_id
        ]
        row["weights_summary"] = " · ".join(parts) if parts else "—"
        return row


class PaWeightCreate(LoginRequiredMixin, CreateView):
    model = PaWeightThis.model
    form_class = PaWeightThis.form_class
    template_name = PaWeightThis.form_template
    login_url = reverse_lazy("login")

    def get_success_url(self):
        return reverse_lazy(PaWeightThis.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "add"
        context["weight_rows"] = get_pa_weight_model_rows()
        return context

    def form_valid(self, form):
        emp = form.cleaned_data["employee_level"]
        form.instance.name = f"{emp.name} PA Weight"
        response = super().form_valid(form)
        save_pa_weight_model_weights(self.object, self.request.POST, self.request.user)
        messages.success(self.request, _("PA weight created successfully."))
        return response


class PaWeightUpdate(LoginRequiredMixin, UpdateView):
    model = PaWeightThis.model
    form_class = PaWeightThis.form_class
    template_name = PaWeightThis.form_template
    login_url = reverse_lazy("login")
    success_url = reverse_lazy(PaWeightThis.url_list)

    def get_queryset(self):
        return PaWeightThis.model.objects.filter(deleted=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mode"] = "edit"
        context["paweight"] = self.object
        context["weight_rows"] = get_pa_weight_model_rows(self.object)
        return context

    def form_valid(self, form):
        emp = form.cleaned_data["employee_level"]
        form.instance.name = f"{emp.name} PA Weight"
        response = super().form_valid(form)
        save_pa_weight_model_weights(self.object, self.request.POST, self.request.user)
        messages.success(self.request, _("PA weight saved successfully."))
        return response


class PaWeightSoftDelete(SoftDelete):
    model = PaWeightThis.model
    namespace = PaWeightThis.namespace
    url_list = PaWeightThis.url_list


@login_required
@csrf_exempt
def pa_weight_batch_update(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)
    field = request.POST.get("field")
    value = request.POST.get("value")
    ids = json.loads(request.POST.get("ids", "[]"))
    if not field or not value or not ids:
        return JsonResponse({"error": "Missing data"}, status=400)
    if field != "status":
        return JsonResponse({"error": "Unsupported field"}, status=400)
    updated, err = _batch_status_update(PaWeightThis.model, ids, value, request.user)
    if err:
        return JsonResponse({"error": err}, status=400)
    return JsonResponse({"updated": updated})


@login_required
@require_POST
def pa_weight_change_status(request, pk):
    obj = get_object_or_404(PaWeightThis.model, pk=pk, deleted=False)
    _, label = toggle_status(obj, request.user)
    label_name = obj.employee_level.name if obj.employee_level_id else str(obj)
    messages.success(request, f"PA weight '{label_name}' has been {label}.")
    return redirect(request.GET.get("next") or request.POST.get("next") or reverse(PaWeightThis.url_edit, args=[obj.pk]))
