from django.shortcuts import render
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def custom_csrf_failure_view(request, reason="", template_name="403_csrf.html"):
    """
    Custom CSRF failure view for HiveForest.
    Provides a user-friendly error response with SweetAlert2 popup modal
    to reload and resynchronize the security session.
    """
    # Force creation of a fresh CSRF token
    fresh_csrf_token = get_token(request)

    # Check for AJAX / JSON requests
    is_ajax = (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("accept", "")
    )
    if is_ajax:
        return JsonResponse(
            {
                "status": "error",
                "error": "csrf_verification_failed",
                "message": "Sesi keamanan (CSRF token) kedaluwarsa atau belum tersinkronisasi. Silakan muat ulang halaman.",
                "reason": str(reason),
                "csrf_token": fresh_csrf_token,
            },
            status=403,
        )

    # Target URL to return to
    next_url = request.POST.get("next") or request.GET.get("next") or "/login/"

    context = {
        "reason": reason,
        "redirect_url": next_url,
        "fresh_csrf_token": fresh_csrf_token,
        "message": "Keamanan Sesi Kedaluwarsa (CSRF Mismatch)",
    }

    response = render(request, template_name, context, status=403)
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response["Pragma"] = "no-cache"
    response["Expires"] = "0"
    return response
