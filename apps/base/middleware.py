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
from apps.base.services.system_log_service import SystemLogService
from apps.base.models.system_log_models import LogAction, LogStatus

_thread_locals = threading.local()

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
            # Determine Action
            path_lower = path.lower()
            if is_api:
                action = LogAction.API_REQUEST
            elif "export" in path_lower or "download" in path_lower:
                action = LogAction.EXPORT
            elif "import" in path_lower or "upload" in path_lower:
                action = LogAction.IMPORT
            elif request.method == "POST":
                if "delete" in path_lower:
                    action = LogAction.DELETE
                elif "add" in path_lower or "create" in path_lower or "new" in path_lower:
                    action = LogAction.CREATE
                elif "edit" in path_lower or "update" in path_lower or "toggle" in path_lower:
                    action = LogAction.UPDATE
                else:
                    action = LogAction.UPDATE
            elif request.method in ["PUT", "PATCH"]:
                action = LogAction.UPDATE
            elif request.method == "DELETE":
                action = LogAction.DELETE
            else:
                action = LogAction.READ

            # Determine Module
            module = "SYSTEM"
            match_app = getattr(request.resolver_match, 'app_name', None) if request.resolver_match else None
            if match_app:
                module = str(match_app).upper()
            else:
                for app_name in ["supplychain", "sales", "crm", "bom", "cms", "finance", "humancapital", "performance", "base", "admin", "users"]:
                    if f"/{app_name}/" in path_lower or path_lower.startswith(f"/{app_name}"):
                        module = app_name.upper()
                        break

            # Determine Feature
            feature = "Page View"
            if request.resolver_match:
                feature = getattr(request.resolver_match, 'view_name', None) or getattr(request.resolver_match, 'url_name', None) or feature
            else:
                feature = path

            # Status & Error info
            status = LogStatus.SUCCESS if response.status_code < 400 else LogStatus.ERROR
            error_msg = None
            resp_data = None
            content_type = response.get('Content-Type', '') if hasattr(response, 'get') else ''
            if is_api and content_type.startswith('application/json'):
                try:
                    resp_data = json.loads(response.content.decode('utf-8') if isinstance(response.content, bytes) else response.content)
                except Exception:
                    pass

            if status == LogStatus.ERROR:
                error_msg = str(resp_data) if resp_data else f"HTTP {response.status_code}"

            user_str = request.user.username if getattr(request, 'user', None) and request.user.is_authenticated else "Anonymous"
            description = f"{user_str} executed {request.method} on {path} [HTTP {response.status_code}]"

            # Query params metadata
            meta = {}
            if request.GET:
                meta["query_params"] = dict(request.GET)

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
                metadata=meta if meta else None,
                log_type="API" if is_api else "WEB_ACTIVITY"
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

