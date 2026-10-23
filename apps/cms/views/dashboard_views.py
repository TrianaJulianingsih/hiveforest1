# ============================================================
#  Name: dashboard_views
#  Type: View
#  Purpose: Render Power BI / embedded dashboards from menu
# ------------------------------------------------------------
#  Path: apps/cms/views/dashboard_views.py
#  Created: Sep/20-2026 by Faisal S
#  Updates: Oct/19-2026 - Clean breadcrumb & subtitle polish
#           Oct/20-2026 - Refactor imports, logging & i18n
# ============================================================
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.cms.models.menu_system_models import MenuItem


@login_required
def dashboard_views(request):
    menu_code = request.GET.get("menu")
    iframe_url = None
    feature_name = "CMS Dashboard"
    description_text = "User viewed a CMS dashboard."
    menu = None

    if menu_code:
        menu = (
            MenuItem.objects.filter(code=menu_code).first()
            or MenuItem.objects.filter(url__icontains=f"menu={menu_code}").first()
            or MenuItem.objects.filter(code__iexact=menu_code).first()
            or MenuItem.objects.filter(initial__iexact=menu_code).first()
            or MenuItem.objects.filter(name__icontains=menu_code).first()
        )
        if menu:
            iframe_url = menu.iframe_url
            feature_name = f"Dashboard: {menu.name}"
            description_text = f"User viewed the '{menu.name}' CMS dashboard."

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="CMS",
        feature=feature_name,
        description=description_text,
        status="SUCCESS",
        log_type="SYSTEM",
    )

    if not iframe_url:
        iframe_url = ""

    active_menu_label = menu.name if menu else (menu_code if menu_code else _("CMS Dashboard"))
    path_segments = [s for s in request.path.strip("/").split("/") if s]
    lang_segment = path_segments[0] if path_segments else "en"

    custom_breadcrumbs = [
        {"name": str(_("Home")), "url": f"/{lang_segment}"},
        {"name": str(_("CMS")), "url": f"/{lang_segment}/cms"},
        {"name": str(_("Dashboard")), "url": f"/{lang_segment}/cms/dashboard_views"},
        {"name": str(active_menu_label), "url": request.get_full_path()},
    ]

    context = {
        "iframe_url": iframe_url,
        "title": "",
        "breadcrumbs": custom_breadcrumbs,
    }
    return render(request, "bi/dashboard_views.html", context)
