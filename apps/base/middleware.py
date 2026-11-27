from datetime import timedelta
from django.utils import timezone, translation
from django.shortcuts import redirect
from django.urls import reverse
from django.conf import settings
from apps.base.models.password_policy_models import PasswordPolicy
from .user_models import ForcePasswordStatus


class PersistLanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(request, "user", None) and request.user.is_authenticated:
            # If language cookie not present yet, activate preferred language from UserProfile
            if not request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME):
                try:
                    profile = getattr(request.user, "userprofile", None)
                    if profile and profile.language:
                        translation.activate(profile.language)
                        if hasattr(request, "session"):
                            request.session[translation.LANGUAGE_SESSION_KEY] = profile.language
                except Exception:
                    pass

        response = self.get_response(request)
        active_language = translation.get_language()
        if active_language and request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME) != active_language:
            response.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                active_language,
                max_age=settings.LANGUAGE_COOKIE_AGE,
                path=settings.LANGUAGE_COOKIE_PATH,
                domain=settings.LANGUAGE_COOKIE_DOMAIN,
                secure=settings.LANGUAGE_COOKIE_SECURE,
                httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
                samesite=settings.LANGUAGE_COOKIE_SAMESITE,
            )
        return response


# ═══════════════════════════════════════════════════════════
# FaisalS | Forgot Password function, Periodic Password Change function, Forced Password Change function
# ═══════════════════════════════════════════════════════════
class ForcePasswordChangeMiddleware:
    ALLOWED_PREFIXES = [
        "/static/",
        "/media/",
        "/admin/",
    ]

    EXEMPT_NAMES = ["password_force_change", "logout"]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            try:
                force_url = reverse("password_force_change")
            except Exception:
                force_url = "/force-change/"

            path = request.path or ""
            if any(path.startswith(pfx) for pfx in self.ALLOWED_PREFIXES):
                return self.get_response(request)

            if not path.startswith(force_url):
                force_checked = request.session.get("force_pwd_checked_at")
                now_ts = timezone.now().timestamp()

                # Re-verify periodically (every 10 minutes) instead of every single HTTP request
                if not force_checked or (now_ts - force_checked) > 600:
                    status, _ = ForcePasswordStatus.objects.get_or_create(user=request.user)

                    is_standard = request.session.get("is_standard_password", False)
                    if is_standard and not status.must_change_password:
                        status.must_change_password = True
                        status.save(update_fields=["must_change_password"])

                    policy = PasswordPolicy.get_active_policy()
                    expiry_days = (
                        policy.password_expiry_days
                        if policy and policy.password_expiry_days is not None
                        else settings.FORCE_PASSWORD_EXPIRY_DAYS
                    )
                    now_time = timezone.now()

                    expired = False
                    if expiry_days and expiry_days > 0:
                        expired = bool(
                            status.last_reset_at
                            and (
                                status.last_reset_at
                                < now_time - timedelta(days=expiry_days)
                            )
                        )

                    if request.session.get("reset_via_forgot", False):
                        status.must_change_password = False
                        status.last_reset_at = now_time
                        status.save()
                        del request.session["reset_via_forgot"]
                    else:
                        if status.must_change_password or expired:
                            if expired and not status.must_change_password:
                                status.must_change_password = True
                                status.save()
                            return redirect("password_force_change")

                    request.session["force_pwd_checked_at"] = now_ts

        return self.get_response(request)


import threading
import json
from django.core.cache import cache
from apps.base.services.system_log_service import SystemLogService, MODULE_NAME_MAP
from apps.base.models.system_log_models import LogAction, LogStatus

_thread_locals = threading.local()

MENU_REGISTRY_CACHE_KEY = "system_log_menu_registry_cache"
MENU_REGISTRY_TTL = 300  # 5 minutes


def _get_menu_registry():
    """
    Returns a cached dictionary mapping normalized URL paths to MenuItem details.
    Allows O(1) matching of incoming HTTP requests to actual application menus.
    """
    cached = cache.get(MENU_REGISTRY_CACHE_KEY)
    if cached is not None:
        return cached

    menu_map = {}
    try:
        from apps.cms.models.menu_system_models import MenuItem
        items = (
            MenuItem.objects.select_related("module", "application")
            .filter(status=1, deleted=False)
            .only("name", "shortname", "url", "module__name", "application__name")
        )
        for item in items:
            raw_url = (item.url or "").strip()
            if not raw_url or raw_url in ("#", ""):
                continue

            clean_url = raw_url.split("?")[0].strip("/").lower()
            for lang in ("en/", "id/"):
                if clean_url.startswith(lang):
                    clean_url = clean_url[len(lang):].strip("/")

            if not clean_url:
                continue

            menu_title = (item.shortname or item.name or "").strip()
            mod_title = (
                item.module.name
                if item.module
                else (item.application.name if item.application else "General")
            ).strip()
            if mod_title.lower() in MODULE_NAME_MAP:
                mod_title = MODULE_NAME_MAP[mod_title.lower()]

            menu_map[clean_url] = {
                "menu_title": menu_title,
                "module_title": mod_title,
                "raw_url": raw_url,
            }

        cache.set(MENU_REGISTRY_CACHE_KEY, menu_map, MENU_REGISTRY_TTL)
    except Exception:
        pass

    return menu_map


def resolve_user_activity(request, response, is_api=False):
    """
    Resolves accurate, human-readable, user-aligned activity parameters:
    (action, module_title, feature_title, description, status, error_msg, log_group, log_type)
    """
    path = (request.path or "").strip()
    path_lower = path.lower()

    # 1. Path normalization
    path_clean = path.split("?")[0].strip("/").lower()
    for lang in ("en/", "id/"):
        if path_clean.startswith(lang):
            path_clean = path_clean[len(lang):].strip("/")

    # 2. Match with active Menu Items
    menu_registry = _get_menu_registry()
    matched_menu = menu_registry.get(path_clean)
    if not matched_menu:
        best_match = None
        best_len = 0
        for url_key, info in menu_registry.items():
            if path_clean == url_key or path_clean.startswith(url_key + "/"):
                if len(url_key) > best_len:
                    best_match = info
                    best_len = len(url_key)
        matched_menu = best_match

    # 3. Determine Module and Base Feature
    if matched_menu:
        module_title = matched_menu["module_title"]
        base_feature = matched_menu["menu_title"]
    else:
        app_label = None
        if request.resolver_match and request.resolver_match.app_name:
            app_label = str(request.resolver_match.app_name).lower()
        else:
            for app_key in MODULE_NAME_MAP.keys():
                if f"/{app_key}/" in path_lower or path_lower.startswith(f"/{app_key}"):
                    app_label = app_key
                    break

        if app_label:
            module_title = MODULE_NAME_MAP.get(app_label, app_label.title())
        elif path_clean.startswith("admin"):
            module_title = "Administration Console"
        else:
            module_title = "System"

        base_feature = None
        if request.resolver_match and request.resolver_match.url_name:
            raw_url_name = str(request.resolver_match.url_name)
            base_feature = raw_url_name.replace("-", " ").replace("_", " ").title()
        elif path_clean:
            segments = [s for s in path_clean.split("/") if s and not s.isdigit() and s not in ("en", "id", "ajax", "api")]
            if segments:
                base_feature = segments[-1].replace("-", " ").replace("_", " ").title()

        if not base_feature:
            base_feature = "Home Dashboard" if not path_clean else "Page View"

    # 4. Check for special Admin paths (/admin/...)
    is_admin_path = path_clean.startswith("admin")
    if is_admin_path and not matched_menu:
        parts = [p for p in path_clean.split("/") if p]
        if len(parts) >= 3:
            admin_app = parts[1]
            admin_model = parts[2].replace("-", " ").replace("_", " ").title()
            module_title = f"{MODULE_NAME_MAP.get(admin_app, admin_app.title())} (Admin)"
            base_feature = f"{admin_model} Admin"

    # 5. Classify Action & Compose User-Facing Description
    is_ajax_table = (
        is_api
        or "ajax" in path_clean
        or "draw" in request.GET
        or request.headers.get("x-requested-with") == "XMLHttpRequest"
        or request.GET.get("format") == "json"
    )

    action = LogAction.READ
    feature = base_feature
    description = ""
    log_group = "WEB_ACTIVITY"
    log_type = "WEB_ACTIVITY"

    if is_ajax_table:
        log_type = "API"
        log_group = "API_TRAFFIC"
        if "autocomplete" in path_clean or "suggest" in path_clean:
            action = LogAction.READ
            feature = f"{base_feature} Autocomplete"
            q = (request.GET.get("q") or request.GET.get("term") or "").strip()
            if q:
                description = f"User queried autocomplete suggestions for '{q}' in {base_feature}."
            else:
                description = f"User retrieved suggestions for {base_feature}."
        else:
            action = LogAction.READ
            feature = f"{base_feature} Table"
            search_val = (request.GET.get("search[value]") or request.GET.get("search") or request.GET.get("q") or "").strip()
            if search_val:
                description = f"User searched '{search_val}' in {base_feature} table."
            else:
                description = f"User loaded data for {base_feature} table."

    elif any(k in path_clean for k in ("export", "download")) or request.GET.get("export"):
        action = LogAction.EXPORT
        log_group = "DATA_CHANGE"
        log_type = "DATA_CHANGE"
        feature = f"{base_feature} Export"
        fmt = "Excel" if ("excel" in path_clean or "xlsx" in path_clean) else "CSV" if "csv" in path_clean else "PDF" if "pdf" in path_clean else "data"
        description = f"User exported {base_feature} {fmt} report."

    elif any(k in path_clean for k in ("import", "upload")):
        action = LogAction.IMPORT
        log_group = "DATA_CHANGE"
        log_type = "DATA_CHANGE"
        feature = f"{base_feature} Import"
        if request.method == "POST":
            description = f"User uploaded and imported data for {base_feature}."
        else:
            description = f"User opened import view for {base_feature}."

    elif any(k in path_clean for k in ("delete", "remove", "destroy")) or request.method == "DELETE":
        action = LogAction.DELETE
        log_group = "DATA_CHANGE"
        log_type = "DATA_CHANGE"
        feature = f"{base_feature} Delete"
        description = f"User deleted record in {base_feature}."

    elif any(k in path_clean for k in ("add", "create", "new")):
        if request.method in ["POST", "PUT"]:
            action = LogAction.CREATE
            log_group = "DATA_CHANGE"
            log_type = "DATA_CHANGE"
            feature = f"{base_feature} Create"
            description = f"User submitted form to create new {base_feature}."
        else:
            action = LogAction.READ
            feature = f"{base_feature} Create Form"
            description = f"User opened form to create new {base_feature}."

    elif any(k in path_clean for k in ("edit", "update", "change", "modify", "toggle")):
        if request.method in ["POST", "PUT", "PATCH"]:
            action = LogAction.UPDATE
            log_group = "DATA_CHANGE"
            log_type = "DATA_CHANGE"
            feature = f"{base_feature} Update"
            description = f"User submitted changes for {base_feature}."
        else:
            action = LogAction.READ
            feature = f"{base_feature} Edit Form"
            description = f"User opened edit form for {base_feature}."

    elif any(k in path_clean for k in ("detail", "view", "preview")):
        action = LogAction.READ
        feature = f"{base_feature} Detail"
        description = f"User viewed details for {base_feature}."

    elif request.method == "GET":
        action = LogAction.READ
        if matched_menu and path_clean == matched_menu["raw_url"].split("?")[0].strip("/").lower():
            feature = matched_menu["menu_title"]
            description = f"User accessed menu '{matched_menu['menu_title']}' ({module_title})."
        elif not path_clean or path_clean == "home":
            feature = "Home Dashboard"
            description = "User accessed Application Home Dashboard."
        else:
            feature = f"{base_feature} List" if not base_feature.endswith("List") and not base_feature.endswith("View") and not base_feature.endswith("Page") and not base_feature.endswith("Dashboard") else base_feature
            description = f"User accessed {feature} ({module_title})."

    else:
        if request.method in ["POST", "PUT", "PATCH"]:
            action = LogAction.UPDATE
            log_group = "DATA_CHANGE"
            log_type = "DATA_CHANGE"
            description = f"User executed action on {base_feature}."
        else:
            action = LogAction.READ
            description = f"User requested {base_feature}."

    # 6. Status and Error Message Handling
    status = LogStatus.SUCCESS if response.status_code < 400 else LogStatus.ERROR
    error_msg = None
    if status == LogStatus.ERROR:
        log_group = "SYSTEM_ERROR"
        if response.status_code == 404:
            description = f"User attempted to access {base_feature} (Page Not Found - 404)."
            error_msg = f"HTTP 404 Not Found: {path}"
        elif response.status_code == 403:
            description = f"User attempted to access {base_feature} (Access Denied - 403)."
            error_msg = f"HTTP 403 Forbidden: {path}"
        elif response.status_code >= 500:
            description = f"User encountered server error on {base_feature} (HTTP {response.status_code})."
            error_msg = f"HTTP {response.status_code} Internal Server Error"
        else:
            description = f"User request on {base_feature} failed with status {response.status_code}."
            error_msg = f"HTTP {response.status_code}"

    return action, module_title, feature, description, status, error_msg, log_group, log_type


class RequestProviderMiddleware:
    """Stores the active HTTP request object in a thread-local variable."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_locals.request = request
        try:
            response = self.get_response(request)
        finally:
            if hasattr(_thread_locals, "request"):
                del _thread_locals.request
        return response

    @classmethod
    def get_current_request(cls):
        return getattr(_thread_locals, "request", None)


class SystemLogMiddleware:
    """
    Comprehensive activity logging middleware.
    Monitors all user requests: Web page navigation, menus, form submissions,
    file exports/imports, REST APIs, and unhandled exceptions.
    """
    IGNORED_PREFIXES = (
        "/static/",
        "/media/",
        "/favicon.ico",
        "/__debug__/",
        "/summernote/",
        "/base/log-click/",
        "/api/log-click/",
        "/.well-known/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or ""

        # Ignore static and internal logging endpoints
        if any(path.startswith(prefix) for prefix in self.IGNORED_PREFIXES) or "log-click" in path:
            return self.get_response(request)

        is_api = path.startswith('/api/') or request.headers.get("x-requested-with") == "XMLHttpRequest"
        payload = None

        if request.method in ['POST', 'PUT', 'PATCH']:
            try:
                if request.content_type == 'application/json':
                    payload = json.loads(request.body.decode("utf-8"))
                else:
                    payload = dict(request.POST)
            except Exception:
                pass

        response = self.get_response(request)

        # If view/handler already logged an explicit SystemLog entry, avoid duplicate
        if getattr(request, '_system_logged', False):
            return response

        try:
            (
                action,
                module,
                feature,
                description,
                status,
                error_msg,
                log_group,
                log_type,
            ) = resolve_user_activity(request, response, is_api)

            # Response JSON data if applicable
            resp_data = None
            content_type = response.get('Content-Type', '') if hasattr(response, 'get') else ''
            if is_api and content_type.startswith('application/json'):
                try:
                    resp_data = json.loads(response.content.decode('utf-8') if isinstance(response.content, bytes) else response.content)
                except Exception:
                    pass

            meta = {}
            if request.GET:
                meta["query_params"] = dict(request.GET)
            meta["application_code"] = "MAIN"
            meta["log_group"] = log_group

            SystemLogService.log(
                request=request,
                action=action,
                module=module,
                feature=feature[:100],
                description=description,
                status=status,
                response_code=response.status_code,
                response_data=json.dumps(resp_data) if resp_data is not None else None,
                new_data=payload,
                error_message=error_msg,
                metadata=meta,
                log_type=log_type
            )
        except Exception:
            pass  # Never disrupt request/response flow on logging failure

        return response

    def process_exception(self, request, exception):
        """Catches and logs unhandled exceptions thrown during request resolution."""
        import traceback
        tb = traceback.format_exc()
        
        feature_name = "Unhandled Exception"
        if request.resolver_match:
            feature_name = f"Exception in {request.resolver_match.view_name}"

        SystemLogService.error(
            request=request,
            module="System",
            feature=feature_name,
            error=exception,
            stack_trace=tb,
            log_type="SYSTEM"
        )
        return None

