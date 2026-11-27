from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.supplychain.services.qad_sd_access_service import has_qad_sd_access
from apps.supplychain.services.qad_sd_service import (
    QAD_SD_DATASETS,
    column_label,
    dataset_title,
    detail_lines_context,
    field_value,
    format_qad_value,
    is_numeric_field,
    qad_sd_translations,
)

TEXT_FIELD_TYPES = (models.CharField, models.TextField)


def _dataset_or_403(request, dataset):
    config = QAD_SD_DATASETS.get(dataset)
    if config is None:
        raise Http404
    if not has_qad_sd_access(request.user, config["access_key"]):
        raise PermissionDenied
    return config


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: qad_sd_list                                         ║
# ║  Type: Function Base View                                  ║
# ║  Purpose: Header list of a QAD dataset (Sales Orders,      ║
# ║           Delivery Orders, Invoices, Work Orders); header  ║
# ║           rows expand into their detail lines              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/views/qad_sd_views.py              ║
# ║  Created: Oct/12-2026                                      ║
# ╚════════════════════════════════════════════════════════════╝
@login_required
def qad_sd_list(request, dataset):
    config = _dataset_or_403(request, dataset)
    model = config["model"]
    t = qad_sd_translations()
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="SupplyChain",
        feature="QAD Sales & Distribution",
        description=f"User accessed {config['title']} list view.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    return render(
        request,
        "qad_sd/list.html",
        {
            "t": t,
            "title": dataset_title(t, dataset),
            "config": config,
            "has_detail": bool(config["detail"]),
            "columns": [
                {
                    "field": field,
                    "label": column_label(t, field, label),
                    "numeric": is_numeric_field(model, field),
                }
                for field, label in config["columns"]
            ],
            "data_url": reverse("supplychain:qad_sd_data", args=[dataset]),
        },
    )


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: QadSdData                                           ║
# ║  Type: Class Base View (AjaxDatatable)                     ║
# ║  Purpose: Server-side DataTables source of qad_sd_list;    ║
# ║           for header/detail datasets column 0 of the       ║
# ║           table is the detail toggle                       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/views/qad_sd_views.py              ║
# ║  Created: Oct/12-2026                                      ║
# ╚════════════════════════════════════════════════════════════╝
class QadSdData(LoginRequiredMixin, AjaxDatatable):

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.dataset = kwargs["dataset"]
            self.config = _dataset_or_403(request, self.dataset)
            self.model = self.config["model"]
            self.columns = [{"field": field} for field, _label in self.config["columns"]]
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = self.model.objects.all()
        if self.config["detail"]:
            qs = qs.annotate(_detail_count=Count(self.config["detail"]["related_name"]))
        return qs

    def get_search_filter(self, search_value):
        search_q = Q()
        for col in self.columns:
            if isinstance(self.model._meta.get_field(col["field"]), TEXT_FIELD_TYPES):
                search_q |= Q(**{f"{col['field']}__icontains": search_value})
        return search_q

    def get_order_field(self, request):
        offset = 1 if self.config["detail"] else 0
        try:
            index = int(request.GET["order[0][column]"]) - offset
            field = self.columns[index]["field"] if index >= 0 else None
        except (KeyError, ValueError, IndexError):
            field = None
        if field is None:
            return list(self.config["default_order"]) + ["pk"]
        descending = request.GET.get("order[0][dir]") == "desc"
        return [f"-{field}" if descending else field, "pk"]

    def format_row(self, obj):
        row = {
            field: format_qad_value(field_value(obj, field))
            for field, _label in self.config["columns"]
        }
        if self.config["detail"]:
            row["detail_count"] = obj._detail_count
            row["lines_url"] = reverse("supplychain:qad_sd_lines", args=[self.dataset, obj.pk])
        return row


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: qad_sd_lines                                        ║
# ║  Type: Function Base View                                  ║
# ║  Purpose: HTML fragment of a header's detail lines, shown  ║
# ║           in the expanded row of qad_sd_list               ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/views/qad_sd_views.py              ║
# ║  Created: Oct/12-2026                                      ║
# ╚════════════════════════════════════════════════════════════╝
@login_required
def qad_sd_lines(request, dataset, pk):
    config = _dataset_or_403(request, dataset)
    if not config["detail"]:
        raise Http404
    obj = get_object_or_404(config["model"], pk=pk)
    return render(request, "qad_sd/detail_lines.html", detail_lines_context(obj, dataset))
