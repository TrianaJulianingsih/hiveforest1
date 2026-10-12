import logging
from concurrent.futures import ThreadPoolExecutor
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone, translation
from django.utils.html import strip_tags

from apps.base.models.system_log_models import LogAction, LogStatus, SystemLog
from apps.base.utils.authentication_utils import get_client_ip, parse_user_agent
from apps.base.utils.geo_utils import format_timezone_aware_now, get_location_and_network_from_ip, get_location_from_ip

logger = logging.getLogger("apps.base.security")

# Thread pool for non-blocking email delivery
_email_executor = ThreadPoolExecutor(max_workers=2)


def get_base_url(request=None) -> str:
    """Resolve base application URL from request or settings."""
    if request:
        try:
            return request.build_absolute_uri("/").rstrip("/")
        except Exception:
            pass

    site_domain = getattr(settings, "SITE_DOMAIN", None)
    if not site_domain:
        allowed_hosts = getattr(settings, "ALLOWED_HOSTS", [])
        site_domain = allowed_hosts[0] if allowed_hosts and allowed_hosts[0] != "*" else "localhost:8000"

    scheme = "https" if getattr(settings, "SECURE_SSL_REDIRECT", False) else "http"
    return f"{scheme}://{site_domain}".rstrip("/")


def get_host_name(request=None) -> str:
    """Resolve host display name (e.g. hiveforest.otsuka.co.id or gitlab.com style)."""
    site_domain = getattr(settings, "SITE_DOMAIN", None)
    if site_domain and site_domain not in ("127.0.0.1", "localhost", "127.0.0.1:8000", "localhost:8000"):
        return site_domain.split(":")[0]

    if request:
        try:
            host_header = request.get_host().split(":")[0]
            if host_header and host_header not in ("127.0.0.1", "localhost", "0.0.0.0"):
                return host_header
        except Exception:
            pass

    allowed_hosts = getattr(settings, "ALLOWED_HOSTS", [])
    valid_hosts = [h.split(":")[0] for h in allowed_hosts if h and h not in ("*", "127.0.0.1", "localhost")]
    if valid_hosts:
        return valid_hosts[0]

    return "hiveforest.otsuka.co.id"


def get_user_profile(user):
    """Safely fetch fresh UserProfile instance from database."""
    if not user or not getattr(user, "pk", None):
        return None
    try:
        from apps.base.models import UserProfile
        return UserProfile.objects.filter(user=user).first()
    except Exception:
        return getattr(user, "userprofile", None)


def get_user_language(user) -> str:
    """Retrieve preferred language from UserProfile with fallback to 'id'."""
    profile = get_user_profile(user)
    if profile and profile.language:
        return profile.language
    return "id"


def get_security_context(request, user) -> dict:
    """
    Extract security metadata: IP address, location, network, browser, OS, device, host, language, and timestamp.
    """
    user_agent_str = request.META.get("HTTP_USER_AGENT", "") if request else ""
    ip_addr = get_client_ip(request) if request else "127.0.0.1"
    browser, operating_system = parse_user_agent(user_agent_str)
    lang = get_user_language(user)
    is_id = (lang == "id")

    location, network = get_location_and_network_from_ip(ip_addr, lang=lang)
    event_time = format_timezone_aware_now(lang=lang)
    base_url = get_base_url(request)
    host = get_host_name(request)

    device_str = f"{browser} pada {operating_system}" if is_id else f"{browser} on {operating_system}"

    user_display = ""
    if user:
        full_name = getattr(user, "get_full_name", lambda: "")()
        user_display = full_name if full_name else getattr(user, "username", "")

    return {
        "user": user,
        "username": getattr(user, "username", "") if user else "",
        "user_email": getattr(user, "email", "") if user else "",
        "user_display_name": user_display,
        "ip_address": ip_addr or "Unknown IP",
        "browser": browser,
        "operating_system": operating_system,
        "device": device_str,
        "location": location,
        "network": network,
        "event_time": event_time,
        "base_url": base_url,
        "host": host,
        "lang": lang,
        "is_indonesian": is_id,
        "password_change_url": f"{base_url}/password-change/",
        "profile_url": f"{base_url}/profile/",
        "logo_url": f"{base_url}/static/adminlte/img/HiveForest.png",
    }


def _send_security_email(
    *,
    recipient_email: str,
    subject: str,
    template_name: str,
    context: dict,
    action: str,
    feature: str,
    user=None,
    request=None,
):
    """
    Core function to render and dispatch security notification emails and log activity.
    """
    if not recipient_email:
        logger.warning(f"Security email not sent: empty recipient for user {user}")
        return False

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None) or getattr(settings, "EMAIL_HOST_USER", "noreply@hiveforest.otsuka.co.id")
    lang = context.get("lang") or "id"

    try:
        with translation.override(lang):
            html_content = render_to_string(template_name, context)
            text_content = strip_tags(html_content)

        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=from_email,
            to=[recipient_email],
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send(fail_silently=False)

        # Log success to SystemLog
        _log_notification_activity(
            user=user,
            action=action,
            feature=feature,
            description=f"Security email notification '{subject}' sent successfully to {recipient_email}.",
            status=LogStatus.SUCCESS,
            ip_address=context.get("ip_address"),
            user_agent=f"{context.get('browser')} on {context.get('operating_system')}",
            request=request,
            metadata={
                "recipient": recipient_email,
                "subject": subject,
                "location": context.get("location"),
                "event_time": context.get("event_time"),
                "language": lang,
            },
        )
        return True

    except Exception as exc:
        logger.error(f"Failed to send security email '{subject}' to {recipient_email}: {exc}", exc_info=True)
        _log_notification_activity(
            user=user,
            action=action,
            feature=feature,
            description=f"Failed to send security email '{subject}' to {recipient_email}. Error: {str(exc)}",
            status=LogStatus.ERROR,
            error_message=str(exc),
            ip_address=context.get("ip_address"),
            user_agent=f"{context.get('browser')} on {context.get('operating_system')}",
            request=request,
            metadata={"recipient": recipient_email, "subject": subject, "language": lang},
        )
        return False


def _log_notification_activity(
    *,
    user,
    action,
    feature,
    description,
    status,
    ip_address=None,
    user_agent=None,
    error_message=None,
    request=None,
    metadata=None,
):
    """Safely write notification log to SystemLog."""
    try:
        req_method = request.method if request else "SYSTEM"
        req_path = request.path if request else "/system/notification"
        SystemLog.objects.create(
            user=user if (user and getattr(user, "pk", None)) else None,
            action=action,
            module="AUTHENTICATION",
            feature=feature,
            object_type="User",
            object_id=str(user.pk) if (user and getattr(user, "pk", None)) else "",
            description=description,
            status=status,
            request_method=req_method,
            request_path=req_path,
            ip_address=ip_address,
            user_agent=user_agent,
            error_message=error_message or "",
            metadata=metadata or {},
        )
    except Exception as e:
        logger.error(f"Failed to write SystemLog for security notification: {e}")


def send_login_notification(request, user):
    """
    Send email notification asynchronously when a user successfully logs in,
    respecting user's login_email_notification preference and language.
    """
    if not user or not getattr(user, "email", None):
        return False

    profile = get_user_profile(user)
    if profile and not getattr(profile, "login_email_notification", True):
        logger.info(f"Skipping login notification: disabled in profile for user '{user.username}'.")
        return False

    context = get_security_context(request, user)
    lang = context.get("lang", "id")

    if lang == "id":
        subject = f"[HiveForest] Pemberitahuan login dari lokasi baru - {context['username']}"
    else:
        subject = f"[HiveForest] Sign-in from new location - {context['username']}"

    # In tests or locmem backend, run synchronously to prevent race conditions and thread isolation
    if getattr(settings, "EMAIL_BACKEND", "").endswith("locmem.EmailBackend"):
        return _send_security_email(
            recipient_email=user.email,
            subject=subject,
            template_name="emails/login_notification.html",
            context=context,
            action=LogAction.LOGIN,
            feature="Login Notification",
            user=user,
            request=request,
        )

    # Dispatch to background thread pool so HTTP response is returned immediately
    try:
        _email_executor.submit(
            _send_security_email,
            recipient_email=user.email,
            subject=subject,
            template_name="emails/login_notification.html",
            context=context,
            action=LogAction.LOGIN,
            feature="Login Notification",
            user=user,
            request=None,
        )
        return True
    except Exception as e:
        logger.error(f"Failed to submit login notification to background executor: {e}")
        return False


def send_password_change_notification(request, user, change_method: str = "User Profile"):
    """
    Send email notification asynchronously when user's password has been changed.
    """
    if not user or not getattr(user, "email", None):
        return False

    context = get_security_context(request, user)
    context["change_method"] = change_method
    lang = context.get("lang", "id")

    if lang == "id":
        subject = f"[HiveForest] Kata sandi berhasil diubah - {context['username']}"
    else:
        subject = f"[HiveForest] Password changed successfully - {context['username']}"

    # In tests or locmem backend, run synchronously
    if getattr(settings, "EMAIL_BACKEND", "").endswith("locmem.EmailBackend"):
        return _send_security_email(
            recipient_email=user.email,
            subject=subject,
            template_name="emails/password_change_notification.html",
            context=context,
            action=LogAction.UPDATE,
            feature="Password Change Notification",
            user=user,
            request=request,
        )

    try:
        _email_executor.submit(
            _send_security_email,
            recipient_email=user.email,
            subject=subject,
            template_name="emails/password_change_notification.html",
            context=context,
            action=LogAction.UPDATE,
            feature="Password Change Notification",
            user=user,
            request=None,
        )
        return True
    except Exception as e:
        logger.error(f"Failed to submit password change notification to background executor: {e}")
        return False


def send_password_reset_request_notification(request, user, reset_url: str):
    """
    Send email notification with password reset link when requested.
    """
    if not user or not getattr(user, "email", None):
        return False

    context = get_security_context(request, user)
    context["reset_url"] = reset_url
    lang = context.get("lang", "id")

    if lang == "id":
        subject = f"[HiveForest] Permintaan Reset Password - {context['username']}"
    else:
        subject = f"[HiveForest] Password Reset Request - {context['username']}"

    if getattr(settings, "EMAIL_BACKEND", "").endswith("locmem.EmailBackend"):
        return _send_security_email(
            recipient_email=user.email,
            subject=subject,
            template_name="emails/password_reset_request_notification.html",
            context=context,
            action=LogAction.UPDATE,
            feature="Forgot Password Notification",
            user=user,
            request=request,
        )

    try:
        _email_executor.submit(
            _send_security_email,
            recipient_email=user.email,
            subject=subject,
            template_name="emails/password_reset_request_notification.html",
            context=context,
            action=LogAction.UPDATE,
            feature="Forgot Password Notification",
            user=user,
            request=None,
        )
        return True
    except Exception as e:
        logger.error(f"Failed to submit password reset notification to background executor: {e}")
        return False


def send_user_created_notification(request, user, raw_password: str, login_url: str = None):
    """
    Send welcome email with initial credentials to newly created user.
    """
    if not user or not getattr(user, "email", None):
        return False

    context = get_security_context(request, user)
    context["raw_password"] = raw_password
    context["password"] = raw_password
    context["login_url"] = login_url or f"{context['base_url']}/login/"
    lang = context.get("lang", "id")

    if lang == "id":
        subject = f"[HiveForest] Akun Pengguna Baru Berhasil Dibuat - {context['username']}"
    else:
        subject = f"[HiveForest] New User Account Created - {context['username']}"

    if getattr(settings, "EMAIL_BACKEND", "").endswith("locmem.EmailBackend"):
        return _send_security_email(
            recipient_email=user.email,
            subject=subject,
            template_name="emails/user_created_notification.html",
            context=context,
            action=LogAction.CREATE,
            feature="User Created Notification",
            user=user,
            request=request,
        )

    try:
        _email_executor.submit(
            _send_security_email,
            recipient_email=user.email,
            subject=subject,
            template_name="emails/user_created_notification.html",
            context=context,
            action=LogAction.CREATE,
            feature="User Created Notification",
            user=user,
            request=None,
        )
        return True
    except Exception as e:
        logger.error(f"Failed to submit user created notification to background executor: {e}")
        return False
