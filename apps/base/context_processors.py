from apps.base.models.permission_models import CMSPermission
from apps.cms.models import ApplicationList, ModuleList, MenuItem
from collections import defaultdict
from django.db.models import Q
from django.core.cache import cache
from django.urls import resolve
from django.utils.text import capfirst
from urllib.parse import unquote, urlparse, parse_qs
from django.conf import settings
from apps.base.models.version_models import AppVersion

# has_access() re-resolves the entire sidebar (apps/modules/menus) against
# CMSPermission on every single page render - ~15-20 queries that used to run
# fresh on every request app-wide, each paying a full network round trip to the
# (remote) database. A short TTL bounds how stale a permission change can appear
# without needing an explicit invalidation hook (same tradeoff the existing
# translation cache in apps/base/utils/translation.py already makes).
HAS_ACCESS_CACHE_TTL = 300


def _resolve_allowed_ids(roles, state_prefix, m2m_field):
    """Return allowed IDs, or None when all active items are allowed."""
    state_field = f"{state_prefix}_state"
    if CMSPermission.objects.filter(role__in=roles, **{state_field: "deny_all"}).exists():
        return set()
    if CMSPermission.objects.filter(role__in=roles, **{state_field: "allow_all"}).exists():
        return None
    return set(
        CMSPermission.objects.filter(role__in=roles, **{state_field: "allow"}).values_list(
            m2m_field, flat=True
        )
    )


HAS_ACCESS_GENERATION_KEY = "has_access_gen"


def _has_access_key(user_id):
    return f"has_access_{user_id}_{cache.get_or_set(HAS_ACCESS_GENERATION_KEY, 0, None)}"


def has_access(request):
    if not request.user.is_authenticated:
        return {"apps_access": [], "mods_access": {}, "menu_access": {}}

    cache_key = _has_access_key(request.user.id)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    result = _compute_has_access(request.user)
    cache.set(cache_key, result, HAS_ACCESS_CACHE_TTL)
    return result


def clear_has_access_cache(user_id=None):
    """Forget one user's cached sidebar access, or everyone's (no user_id) after a role/group/access change."""
    if user_id is not None:
        cache.delete(_has_access_key(user_id))
        return
    try:
        cache.incr(HAS_ACCESS_GENERATION_KEY)
    except ValueError:
        cache.set(HAS_ACCESS_GENERATION_KEY, 1, None)


def _compute_has_access(user):
    if getattr(user, "is_superuser", False):
        allowed_app_ids = None
        allowed_mod_ids = None
        allowed_menu_ids = None
    else:
        from apps.base.utils.data_scope_utils import user_roles
        roles = user_roles(user)  # same active roles CMSPermission.has_permission uses

        # Application permissions
        allowed_app_ids = _resolve_allowed_ids(roles, "apps", "application")
        allowed_mod_ids = _resolve_allowed_ids(roles, "mods", "module")
        allowed_menu_ids = _resolve_allowed_ids(roles, "menu", "menu")

    apps_access = ApplicationList.objects.filter(status=1, deleted=False)
    if allowed_app_ids is not None:
        apps_access = apps_access.filter(id__in=allowed_app_ids)
    apps_access = apps_access.order_by("order").distinct()

    active_app_ids = set(apps_access.values_list("id", flat=True))

    # Module permissions - only active modules (status=1) belonging to active applications
    modules = ModuleList.objects.filter(
        status=1,
        deleted=False,
        application_id__in=active_app_ids,
        application__status=1,
        application__deleted=False,
    )
    if allowed_mod_ids is not None:
        modules = modules.filter(id__in=allowed_mod_ids)
    modules = modules.order_by("order").distinct()

    active_mod_ids = set(modules.values_list("id", flat=True))

    # Menus permissions - only active menus (status=1) belonging to active modules or applications
    menus = MenuItem.objects.filter(status=1, deleted=False)

    if user.is_superuser:
        menus = menus.exclude(
            code__in=[
                "HC-DSH-LRN-USR",
                "HC-DSH-LRN-SCH",
            ]
        )
    if allowed_menu_ids is not None:
        menus = menus.filter(id__in=allowed_menu_ids)

    menus = (
        menus.filter(
            Q(module_id__in=active_mod_ids, module__status=1, module__deleted=False)
            | Q(module_id__isnull=True, application_id__in=active_app_ids, application__status=1, application__deleted=False)
        )
        .order_by("order")
        .distinct()
    )
    # Map menus to modules
    menu_access = defaultdict(list)
    menu_by_module = defaultdict(list)
    for menu in menus:
        menu_by_module[menu.module_id].append(menu)

    for module_id, menu_list in menu_by_module.items():
        menu_access[module_id] = build_menu_tree(menu_list)

    menu_by_application = defaultdict(list)
    for menu in menus:
        if menu.module_id is None and menu.parent_id is None and menu.application_id:
            menu_by_application[menu.application_id].append(menu)

    for app_id, menu_list in menu_by_application.items():
        menu_access[f"app_{app_id}"] = build_menu_tree(menu_list)

    # Map modules to applications (deduplicate and only include modules with active menus or valid URL)
    mods_access = defaultdict(list)
    seen_module_keys = set()
    for module in modules:
        mod_key = (module.application_id, module.code or module.name)
        if mod_key in seen_module_keys:
            continue
        has_menus = bool(menu_access.get(module.id))
        mod_url = getattr(module, "url", None)
        has_url = bool(mod_url and mod_url not in ("#", ""))
        if has_menus or has_url:
            mods_access[module.application_id].append(module)
            seen_module_keys.add(mod_key)

    return {
        "apps_access": list(apps_access),
        "mods_access": dict(mods_access),
        "menu_access": dict(menu_access),
    }


def build_menu_tree(flat_menus):
    menu_dict = {menu.id: menu for menu in flat_menus}
    for menu in flat_menus:
        menu.children_list = []

    root_menus = []
    for menu in flat_menus:
        if menu.parent_id:
            parent = menu_dict.get(menu.parent_id)
            if parent:
                parent.children_list.append(menu)
        else:
            root_menus.append(menu)

    return root_menus


def breadcrumbs(request):
    path = request.path.strip("/")  # Remove leading/trailing slashes
    segments = path.split("/")  # Split URL path into segments
    query_params = parse_qs(request.GET.urlencode())  # Parse query parameters

    breadcrumbs = []
    url = ""

    # Build breadcrumbs for hierarchical structure
    for segment in segments:
        if segment.isdigit():  # Handle IDs (e.g., /product/42/)
            continue  # Skip adding raw IDs in breadcrumbs
        url += f"/{segment}"
        name = unquote(segment.replace("-", " "))  # Replace '-' with space
        breadcrumbs.append({"name": capfirst(name), "url": url})

    # Handle special cases for detail pages with IDs
    if segments[-1].isdigit():
        breadcrumbs.append({"name": f"ID {segments[-1]}", "url": request.path})

    # Handle query parameters (non-hierarchical)
    if query_params:
        query_str = "&".join(f"{k}={v[0]}" for k, v in query_params.items())
        breadcrumbs.append(
            {"name": f"Search: {query_str}", "url": f"{request.path}?{query_str}"}
        )

    return {"breadcrumbs": breadcrumbs}


def project_settings(request):
    return {"PROJECT_NAME": settings.PROJECT_NAME}


# ═══════════════════════════════════════════════════════════
# FaisalS | Version History App
# ═══════════════════════════════════════════════════════════
def version_context(request):
    current_version = AppVersion.get_current_version()
    return {
        "app_version": (
            f"{current_version.version_number}"
            if current_version
            else None
        ),
        "app_version_full": current_version if current_version else None,
        "version": current_version,
        "current_version": current_version,
    }
