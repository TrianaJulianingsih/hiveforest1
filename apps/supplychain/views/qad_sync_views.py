# ============================================================
#  Name: QAD SCM Sync Views
#  Type: View
#  Purpose: QAD ERP synchronization monitor views
#           (Frontend and Admin versions)
# ------------------------------------------------------------
#  Path: apps/supplychain/views/qad_sync_views.py
#  Created: Sep/2026 by dsuherdi
#  Updates: Oct/19-2026 - Added Frontend HTML version and
#           dual-version navigation
#           Oct/20-2026 - Added permission guards & clean code
# ============================================================

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.supplychain.forms.qad_sync_forms import QadSyncForm
from apps.supplychain.services.qad_sync_service import (
    QadSyncMonitorService,
    build_monitor,
    format_qad_date,
)

CHANGE_ITEMS_LIMIT = 100


def _has_qad_sync_access(user):
    """Check permission with universal superadmin & staff bypass."""
    return (
        getattr(user, "is_superuser", False)
        or getattr(user, "is_staff", False)
        or user.has_perm("supplychain.view_manufacturingitem")
    )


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


def _log_view(request, description, status="SUCCESS"):
    try:
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="QAD SCM Sync Monitor",
            description=description,
            status=status,
            log_type="SYSTEM",
        )
    except Exception:
        pass


@login_required
def qad_sync(request):
    """
    SCM Synchronization Monitor view (Frontend version).
    """
    if not _has_qad_sync_access(request.user):
        raise PermissionDenied("You do not have permission to view SCM Synchronization Monitor.")

    form = QadSyncForm(request.GET)
    monitor, detail = ({"summaries": []}, None)
    if form.is_valid():
        monitor, detail = _load_monitor(form)

    _log_view(request, "User viewed SCM Sync Monitor.")

    context = {
        "title": _("SCM Sync Monitor"),
        "form": form,
        "detail": detail,
        "is_admin_version": False,
        **monitor,
    }
    return render(request, "qad_sync/monitor.html", context)


@login_required
def admin_qad_sync(request):
    """
    SCM Synchronization Monitor view for Django Admin.
    Renders with the Django Admin layout (admin/base.html).
    """
    if not (getattr(request.user, "is_staff", False) or getattr(request.user, "is_superuser", False)):
        raise PermissionDenied("You must be staff to access this admin view.")

    form = QadSyncForm(request.GET)
    monitor, detail = ({"summaries": []}, None)
    if form.is_valid():
        monitor, detail = _load_monitor(form)

    _log_view(request, "User viewed SCM Sync Monitor (Admin Django).")

    context = {
        "title": _("SCM Sync Monitor (Admin)"),
        "form": form,
        "detail": detail,
        "is_admin_version": True,
        **monitor,
    }
    return render(request, "admin/supplychain/qad_sync/monitor.html", context)


@login_required
def qad_sync_frontend(request):
    """
    Alias to SCM Sync Monitor.
    """
    return qad_sync(request)


@login_required
def qad_sync_data(request):
    """
    AJAX endpoint returning JSON data for the SCM Sync Monitor.
    """
    if not _has_qad_sync_access(request.user):
        return JsonResponse({"status": "error", "message": "Permission denied."}, status=403)

    form = QadSyncForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"status": "error", "errors": form.errors}, status=400)

    try:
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
                        "date": _date(item["date"]),
                        "added_date": _date(item["added_date"]),
                    }
                    for item in detail["items"]
                ],
            }
        return JsonResponse(payload)
    except Exception as e:
        _log_view(request, f"Error refreshing QAD SCM Sync Monitor data: {e}", status="FAILED")
        return JsonResponse({"status": "error", "message": str(e)}, status=500)
