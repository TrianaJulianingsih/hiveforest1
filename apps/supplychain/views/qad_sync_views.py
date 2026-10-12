from django.contrib.admin.views.decorators import staff_member_required
from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.supplychain.forms.qad_sync_forms import QadSyncForm
from apps.supplychain.services.qad_sync_service import (
    QadSyncMonitorService,
    build_monitor,
    format_qad_date,
)

CHANGE_ITEMS_LIMIT = 100


def _load_monitor(form):
    """
    Returns (monitor, detail) for a valid form; detail is None when no dataset is selected.
    """
    dataset = form.cleaned_data["dataset"]
    sync_date = form.cleaned_data["sync_date"]
    source_file = form.cleaned_data["source_file"]

    monitor = build_monitor(dataset, sync_date, source_file)
    if not dataset:
        return monitor, None

    service = QadSyncMonitorService(dataset, source_file)
    summary = monitor["summaries"][0]
    detail = {
        "key": dataset,
        "label": summary["label"],
        "sync_date": summary["sync_date"],
        "show_part": bool(service.config["part_field"]),
        "show_source_file": service.has_source_file,
        "items": [],
        "error": summary["error"],
        "limit": CHANGE_ITEMS_LIMIT,
    }
    if not detail["error"]:
        try:
            detail["items"] = service.change_items(summary["sync_date"], CHANGE_ITEMS_LIMIT)
        except DatabaseError as error:
            detail["error"] = str(error).splitlines()[0]
    return monitor, detail


def _log_view(request, description):
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="SupplyChain",
        feature="QAD SCM Sync Monitor",
        description=description,
        status="SUCCESS",
        log_type="SYSTEM",
    )


@staff_member_required
def qad_sync(request):
    form = QadSyncForm(request.GET)
    monitor, detail = ({"summaries": []}, None)
    if form.is_valid():
        monitor, detail = _load_monitor(form)

    _log_view(request, "User viewed QAD SCM Sync Monitor.")

    context = {
        "title": "QAD SCM Sync Monitor",
        "breadcrumbs": "Supply Chain",
        "form": form,
        "detail": detail,
        **monitor,
    }
    return render(request, "qad_sync/monitor.html", context)


@staff_member_required
def qad_sync_data(request):
    form = QadSyncForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"status": "error", "errors": form.errors}, status=400)

    monitor, detail = _load_monitor(form)
    _log_view(request, "User refreshed QAD SCM Sync Monitor data.")

    def _date(value):
        return value.isoformat() if value else None

    payload = {
        "status": "success",
        "overall_last_display": monitor["overall_last_display"],
        "total_new": monitor["total_new"],
        "total_updated": monitor["total_updated"],
        "summaries": [
            {
                "key": s["key"],
                "label": s["label"],
                "error": s["error"],
                "total": s["total"],
                "last_date_display": s["last_date_display"],
                "sync_date": _date(s["sync_date"]),
                "new_count": s["new_count"],
                "updated_count": s["updated_count"],
                "last_source_file": s["last_source_file"],
            }
            for s in monitor["summaries"]
        ],
    }
    if detail:
        payload["detail"] = {
            **detail,
            "sync_date": _date(detail["sync_date"]),
            "items": [
                {
                    **item,
                    "qad_cat": format_qad_date(item["qad_cat"]),
                    "qad_uat": format_qad_date(item["qad_uat"]),
                }
                for item in detail["items"]
            ],
        }
    return JsonResponse(payload)
