# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Console Navigation Utilities                         ║
# ║  Type: Utility Module                                      ║
# ║  Purpose: Handle safe return/next URL redirects for forms  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/base/utils/console_nav_utils.py                ║
# ╚════════════════════════════════════════════════════════════╝

from django.utils.http import url_has_allowed_host_and_scheme


def safe_next(request, fallback):
    """The ?next= (or posted next) URL if it points back into this site, else fallback. Used by Cancel/Save on console forms."""
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return nxt
    return str(fallback)
