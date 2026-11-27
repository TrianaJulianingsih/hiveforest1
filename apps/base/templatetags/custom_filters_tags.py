import os

from django import template
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage
from django.urls import resolve, Resolver404
from django.conf import settings
from urllib.parse import parse_qsl, urlsplit, urlencode

register = template.Library()


@register.simple_tag
def static_v(path):
    """Same as {% static %} but appends the file's on-disk mtime as a cache-
    busting query string, so an edited JS/CSS file doesn't keep serving from
    a browser's stale cache under the same URL (bit us repeatedly on the
    Console Access screens)."""
    url = staticfiles_storage.url(path)
    try:
        abs_path = finders.find(path)
        version = int(os.path.getmtime(abs_path)) if abs_path else 0
    except (OSError, TypeError):
        version = 0
    return f"{url}?v={version}"


@register.simple_tag
def can_manage_cycle_targets(user):
    if not getattr(user, "is_authenticated", False):
        return False

    if getattr(user, "is_superuser", False):
        return True

    try:
        from apps.bom.repositories.best_estimate_repository import (
            BestEstimateRepository,
        )

        assignment = BestEstimateRepository.get_user_assignment(user)
        
        # Allow HO assignment
        if BestEstimateRepository.is_ho_assignment(assignment):
            return True
            
        # Allow RM assignment
        if BestEstimateRepository.is_rm_assignment(assignment):
            return True

        # Allow users given explicit menu access via CMSPermission
        try:
            from apps.cms.models.menu_system_models import MenuItem
            from apps.base.models.permission_models import CMSPermission
            
            menu = MenuItem.objects.filter(code="BO907").first() or MenuItem.objects.filter(url="/bom/cycle-targets").first()
            if menu and CMSPermission.has_permission(user, menu=menu):
                return True
        except Exception:
            pass
            
        return False
    except Exception:
        return False


def _path_contains_segment(path: str, pattern: str) -> bool:
    if not path or not pattern:
        return False
    segment = f"/{pattern}"
    index = path.find(segment)
    if index == -1:
        return False
    end_index = index + len(segment)
    if end_index == len(path):
        return True
    next_char = path[end_index]
    return next_char in {"/", "?", "#"}


@register.simple_tag(takes_context=True)
def active_admin(context, *patterns):
    request = context.get("request")
    if not request:
        return ""

    for pattern in patterns:
        if not pattern:
            continue

        if _path_contains_segment(request.path, pattern):
            return "active"

        try:
            match = resolve(request.path)
        except Resolver404:
            match = None

        if match and match.url_name == pattern:
            return "active"

    return ""


@register.simple_tag(takes_context=True)
def menu_open_admin(context, *patterns):
    request = context.get("request")
    if not request:
        return ""

    for pattern in patterns:
        if not pattern:
            continue

        if pattern in request.path:
            return "menu-open"

        try:
            if resolve(request.path).url_name == pattern:
                return "menu-open"
        except Resolver404:
            pass

        if "/" in pattern:
            app, model = pattern.split("/", 1)
            if f"/{app}/{model}" in request.path:
                return "menu-open"

    return ""


@register.filter(name="dict_key")
def dict_key(dictionary, key):
    if not isinstance(dictionary, dict):
        return []
    return dictionary.get(key, [])


@register.filter(name="dotformat")
def dotformat(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return value
    return f"{value:,}".replace(",", ".")


@register.filter(name="compact_number")
def compact_number(value, language="en"):
    # Mirrors formatCompactIDR() in hospital_sales_dashboard.html.
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value

    is_indonesian = str(language or "en").lower().startswith("id")
    thousand, million, billion, trillion = ("rb", "jt", "M", "T") if is_indonesian else ("K", "Mio", "Bio", "T")

    abs_value = abs(value)
    if abs_value >= 1e12:
        suffix, divisor = trillion, 1e12
    elif abs_value >= 1e9:
        suffix, divisor = billion, 1e9
    elif abs_value >= 1e6:
        suffix, divisor = million, 1e6
    elif abs_value >= 1e3:
        suffix, divisor = thousand, 1e3
    else:
        return f"{value:,.0f}".replace(",", ".")

    # Always 2 decimals, no trailing-zero stripping.
    return f"{value / divisor:.2f} {suffix}"


@register.simple_tag(takes_context=True)
def active(context, pattern_or_urlname):
    request = context.get("request")
    if not request:
        return ""
    if pattern_or_urlname and pattern_or_urlname in request.path:
        return "active"
    try:
        if resolve(request.path).url_name == pattern_or_urlname:
            return "active"
    except Resolver404:
        pass
    return ""


@register.simple_tag(takes_context=True)
def menu_open(context, *patterns):
    request = context.get("request")
    if not request:
        return ""
    for pattern in patterns:
        if not pattern:
            continue
        if pattern in request.path:
            return "menu-open"
        try:
            if resolve(request.path).url_name == pattern:
                return "menu-open"
        except Resolver404:
            pass
    return ""


def _normalized_path(path: str) -> str:
    if not path:
        return ""
    path = path.split("?")[0].split("#")[0]
    codes = {code for code, _ in getattr(settings, "LANGUAGES", [])}
    segments = path.lstrip("/").split("/")
    if segments and segments[0] in codes:
        segments = segments[1:]
        path = "/" + "/".join(segments)
        if path == "/":
            path = "/"
    if path.endswith("/") and path != "/":
        path = path[:-1]
    return path or "/"


def _normalized_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlsplit(str(url).strip())
    normalized_path = _normalized_path(parsed.path or "")
    query_items = parse_qsl(parsed.query, keep_blank_values=True)
    if not query_items:
        return normalized_path
    normalized_query = urlencode(sorted(query_items), doseq=True)
    return f"{normalized_path}?{normalized_query}"


def _segment_prefix_match(current_norm: str, candidate_norm: str) -> bool:
    if not candidate_norm:
        return False
    base = candidate_norm.rstrip("/")
    if current_norm == base:
        return True
    if current_norm.startswith(base):
        idx = len(base)
        if len(current_norm) == idx or current_norm[idx] == "/":
            return True
    return False


def _matches_menu_url(current_url: str, candidate_url: str) -> bool:
    candidate_norm = _normalized_url(candidate_url)
    if not candidate_norm or candidate_norm in {"", "#"}:
        return False
    current_norm = _normalized_url(current_url)
    if "?" in candidate_norm:
        return current_norm == candidate_norm
    current_path = current_norm.split("?", 1)[0]
    candidate_path = candidate_norm.split("?", 1)[0]
    return _segment_prefix_match(current_path, candidate_path)


def _normalized_pattern(pattern: str, *, force_admin: bool = False) -> str:
    if not pattern:
        return ""
    pattern = pattern.strip()
    if not pattern:
        return ""
    if not pattern.startswith("/"):
        pattern = f"/{pattern}"
    if force_admin and not pattern.startswith("/admin/"):
        pattern = f"/admin{pattern}"
    return _normalized_path(pattern)


@register.simple_tag(takes_context=True)
def safe_menu_active(context, menu_url):
    request = context.get("request")
    if not request or not menu_url:
        return ""
    current = request.get_full_path()
    raw_target = str(menu_url)
    target = _normalized_path(raw_target)
    force_admin = _normalized_path(request.path).startswith("/admin/")
    if force_admin and not target.startswith("/admin/") and not raw_target.startswith("http"):
        target = _normalized_pattern(raw_target, force_admin=True)
    if target in {"", "#"}:
        return ""
    if _matches_menu_url(current, raw_target if "?" in raw_target else target):
        return "active"
    return ""


@register.simple_tag(takes_context=True)
def safe_menu_open(context, menu_url):
    request = context.get("request")
    if not request or not menu_url:
        return ""
    current = request.get_full_path()
    raw_target = str(menu_url)
    target = _normalized_path(raw_target)
    force_admin = _normalized_path(request.path).startswith("/admin/")
    if force_admin and not target.startswith("/admin/") and not raw_target.startswith("http"):
        target = _normalized_pattern(raw_target, force_admin=True)
    if target in {"", "#"}:
        return ""
    if _matches_menu_url(current, raw_target if "?" in raw_target else target):
        return "menu-open"
    return ""


def _iter_descendant_urls(menu, depth=0, max_depth=10):
    if depth > max_depth or menu is None:
        return
    children_candidates = []
    if isinstance(menu, dict):
        for key in ("children_list", "children", "items"):
            value = menu.get(key)
            if value:
                try:
                    children_candidates = list(value)
                except Exception:
                    children_candidates = []
                break
    else:
        for attr in ("children_list", "children", "items"):
            if hasattr(menu, attr):
                value = getattr(menu, attr)
                if value:
                    try:
                        children_candidates = list(value)
                    except Exception:
                        children_candidates = []
                    break
    for child in children_candidates:
        url = (
            child.get("url") if isinstance(child, dict) else getattr(child, "url", None)
        )
        if url and url not in ("", "#"):
            yield str(url)
        yield from _iter_descendant_urls(child, depth + 1, max_depth=max_depth)


def _collect_all_urls(menu):
    urls = []
    base_url = menu.get("url") if isinstance(menu, dict) else getattr(menu, "url", None)
    if base_url:
        urls.append(str(base_url))
    for u in _iter_descendant_urls(menu):
        urls.append(u)
    return urls


def _matches_path(current_norm, candidate_norm):
    if not candidate_norm or candidate_norm in {"", "#"}:
        return False
    return _matches_menu_url(current_norm, candidate_norm)


@register.simple_tag(takes_context=True)
def menu_group_open(context, *groups):
    request = context.get("request")
    if not request:
        return ""
    current = request.get_full_path()
    menu_access = context.get("menu_access") or {}
    for group in groups:
        if not group:
            continue
        try:
            iterable = list(group)
        except Exception:
            iterable = []
        for menu in iterable:
            for url in _collect_all_urls(menu):
                if _matches_path(current, url):
                    return "menu-open"
            menu_id = getattr(menu, "id", None)
            if menu_id and menu_id in menu_access:
                for sub_menu in menu_access[menu_id]:
                    for url in _collect_all_urls(sub_menu):
                        if _matches_path(current, url):
                            return "menu-open"
    return ""


@register.simple_tag(takes_context=True)
def menu_group_active(context, *groups):
    request = context.get("request")
    if not request:
        return ""
    current = request.get_full_path()
    menu_access = context.get("menu_access") or {}
    for group in groups:
        if not group:
            continue
        try:
            iterable = list(group)
        except Exception:
            iterable = []
        for menu in iterable:
            for url in _collect_all_urls(menu):
                if _matches_path(current, url):
                    return "active"
            menu_id = getattr(menu, "id", None)
            if menu_id and menu_id in menu_access:
                for sub_menu in menu_access[menu_id]:
                    for url in _collect_all_urls(sub_menu):
                        if _matches_path(current, url):
                            return "active"
    return ""


@register.simple_tag(takes_context=True)
def menu_open_children(context, menu):
    request = context.get("request")
    if not request or not menu:
        return ""
    current = request.get_full_path()
    parent_url = menu.get("url") if isinstance(menu, dict) else getattr(menu, "url", "")
    if _matches_path(current, parent_url):
        return "menu-open"
    for url in _iter_descendant_urls(menu):
        if _matches_path(current, url):
            return "menu-open"
    return ""


@register.simple_tag(takes_context=True)
def menu_active_or_child(context, menu):
    request = context.get("request")
    if not request or not menu:
        return ""
    current = request.get_full_path()
    parent_url = menu.get("url") if isinstance(menu, dict) else getattr(menu, "url", "")
    if _matches_path(current, parent_url):
        return "active"
    for url in _iter_descendant_urls(menu):
        if _matches_path(current, url):
            return "active"
    return ""


@register.simple_tag(takes_context=True)
def active_admin_exact(context, pattern):
    request = context.get("request")
    if not request or not pattern:
        return ""
    current = _normalized_path(request.path)
    target = _normalized_pattern(pattern, force_admin=current.startswith("/admin/"))
    if current == target:
        return "active"
    return ""


from decimal import Decimal, InvalidOperation


@register.filter(name="format_num")
def format_num(value, decimals=2):
    """Format number with thousands separator comma and fixed decimal places."""
    if value is None or value == "":
        return "-"
    try:
        d = Decimal(str(value))
        fmt = f"{{:,.{decimals}f}}"
        return fmt.format(d)
    except (InvalidOperation, ValueError, TypeError):
        return value


@register.filter(name="format_coo")
def format_coo(value):
    """Format COO number to preserve leading zeros and avoid '1.0' float formatting."""
    if not value or str(value).strip().lower() in ["", "none", "nan", "-"]:
        return "-"
    s = str(value).strip()
    if s.endswith(".0"):
        s = s[:-2]
    if s.isdigit() and len(s) < 3:
        s = s.zfill(3)
    return s


@register.filter(name="format_qty")
def format_qty(value):
    """Format quantity nicely without unnecessary trailing zeros if whole."""
    if value is None or value == "":
        return "-"
    try:
        d = Decimal(str(value))
        if d == d.to_integral():
            return f"{int(d):,}"
        return f"{d:,.2f}"
    except Exception:
        return value


@register.filter(name="safe_url")
def safe_url(url):
    """Ensures internal menu and module URLs start with '/' so browsers
    do not treat them as relative paths to the current active page
    (e.g., resolving 'admin' as '/en/base/users/admin').
    """
    if not url or url == "#":
        return "#"
    url_str = str(url).strip()
    if (
        url_str.startswith("/")
        or url_str.startswith("http://")
        or url_str.startswith("https://")
        or url_str.startswith("#")
        or url_str.startswith("javascript:")
    ):
        return url_str
    return f"/{url_str}"


__all__ = [
    "dict_key",
    "dotformat",
    "compact_number",
    "active",
    "menu_open",
    "safe_menu_active",
    "safe_menu_open",
    "menu_group_open",
    "menu_group_active",
    "menu_open_children",
    "menu_active_or_child",
    "active_admin_exact",
    "format_num",
    "format_coo",
    "format_qty",
    "safe_url",
]

