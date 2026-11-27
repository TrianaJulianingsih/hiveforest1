from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.shortcuts import render
from apps.base.models.version_models import AppVersion
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from apps.base.models.permission_models import CMSPermission

# ═══════════════════════════════════════════════════════════
# FaisalS | Version History App
# ═══════════════════════════════════════════════════════════


@login_required
def version_history(request):
    versions_qs = AppVersion.get_ordered_versions()
    current_version = AppVersion.get_current_version()

    paginator = Paginator(versions_qs, 5)
    page_number = request.GET.get("page", 1)
    try:
        versions = paginator.page(page_number)
    except PageNotAnInteger:
        versions = paginator.page(1)
    except EmptyPage:
        versions = paginator.page(paginator.num_pages)

    page_range = paginator.get_elided_page_range(
        number=versions.number,
        on_each_side=2,
        on_ends=1,
    )

    context = {
        "versions": versions,
        "page_range": page_range,
        "current_version": current_version,
        "page_title": "Version History",
    }

    return render(request, "base/version_history.html", context)


@login_required
def admin_version_history(request):
    # # Cek permission admin (akses menu admin)
    # if not CMSPermission.has_permission(request.user, menu="admin_version_history"):
    #     raise PermissionDenied("You do not have permission to access this page.")

    versions_qs = AppVersion.get_ordered_versions()
    current_version = AppVersion.get_current_version()

    paginator = Paginator(versions_qs, 5)
    page_number = request.GET.get("page", 1)
    try:
        versions = paginator.page(page_number)
    except PageNotAnInteger:
        versions = paginator.page(1)
    except EmptyPage:
        versions = paginator.page(paginator.num_pages)

    page_range = paginator.get_elided_page_range(
        number=versions.number,
        on_each_side=2,
        on_ends=1,
    )

    context = {
        "versions": versions,
        "page_range": page_range,
        "current_version": current_version,
        "page_title": "Version History",
    }

    return render(request, "admin/base/version_history.html", context)
