import ipaddress
import logging
import urllib.request
import json
from datetime import datetime
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger("apps.base.security")

INDONESIAN_MONTHS = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April", 5: "Mei", 6: "Juni",
    7: "Juli", 8: "Agustus", 9: "September", 10: "Oktober", 11: "November", 12: "Desember"
}

ENGLISH_MONTHS = {
    1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
    7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December"
}


def is_private_ip(ip_str: str) -> bool:
    """Check if the given IP address is private, loopback, or reserved."""
    if not ip_str:
        return True
    try:
        ip_obj = ipaddress.ip_address(ip_str.strip())
        return ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved or ip_obj.is_link_local
    except ValueError:
        return True


def get_location_and_network_from_ip(ip_str: str, lang: str = "id") -> tuple[str, str]:
    """
    Resolve approximate geographic location and device network from an IP address.
    Returns (location, network), e.g. ("Jakarta, Indonesia", "PT Telkom Indonesia").
    Uses cache and fast timeout to never block user requests.
    """
    is_id = (lang == "id")
    if not ip_str:
        loc = "Jakarta, Indonesia" if is_id else "Jakarta, Indonesia"
        net = "Jaringan Korporat Otsuka (Intranet)" if is_id else "Otsuka Corporate Intranet"
        return loc, net

    ip_clean = ip_str.strip()
    if is_private_ip(ip_clean):
        if ip_clean in ("127.0.0.1", "::1", "localhost"):
            loc = "Jakarta, Indonesia (Perangkat Lokal)" if is_id else "Jakarta, Indonesia (Local Device)"
            net = "Jaringan Lokal (Localhost / Development)" if is_id else "Localhost Network"
        elif ip_clean.startswith("10.") or ip_clean.startswith("172.") or ip_clean.startswith("192.168."):
            loc = "Jakarta, Indonesia (Head Office Otsuka)" if is_id else "Jakarta, Indonesia (Otsuka Head Office)"
            net = "Jaringan Korporat Otsuka (Intranet)" if is_id else "Otsuka Corporate Intranet"
        else:
            loc = "Indonesia (Jaringan Internal)" if is_id else "Indonesia (Internal Network)"
            net = "Jaringan Internal Korporat" if is_id else "Internal Corporate Network"
        return loc, net

    cache_key = f"geoip_loc_net_{ip_clean.replace(':', '_')}_{lang}"
    cached_data = cache.get(cache_key)
    if cached_data and isinstance(cached_data, (list, tuple)) and len(cached_data) == 2:
        return cached_data[0], cached_data[1]

    # Attempt lightweight lookup via ip-api with fast timeout
    try:
        url = f"http://ip-api.com/json/{ip_clean}?fields=status,country,regionName,city,isp,org,as,query"
        req = urllib.request.Request(url, headers={"User-Agent": "HiveForest-Security/1.0"})
        with urllib.request.urlopen(req, timeout=1.8) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("status") == "success":
                    city = (data.get("city") or "").strip()
                    country = (data.get("country") or "Indonesia").strip()
                    
                    if city and country and city.lower() != country.lower():
                        location_str = f"{city}, {country}"
                    elif city:
                        location_str = city
                    else:
                        location_str = country

                    isp = (data.get("isp") or "").strip()
                    org = (data.get("org") or "").strip()
                    as_name = (data.get("as") or "").strip()
                    
                    # Choose cleanest network name
                    if isp and "otsuka" in isp.lower():
                        network_str = isp
                    elif org and "otsuka" in org.lower():
                        network_str = org
                    elif isp:
                        network_str = isp
                    elif org:
                        network_str = org
                    elif as_name:
                        network_str = as_name
                    else:
                        network_str = "Jaringan Publik (ISP)" if is_id else "Public Internet Provider"

                    result = (location_str, network_str)
                    cache.set(cache_key, result, timeout=86400 * 7)  # 7 days cache
                    return result
    except Exception as e:
        logger.debug(f"GeoIP resolution failed for IP {ip_clean}: {e}")

    # Fallback default location & network
    fallback_loc = "Jakarta, Indonesia"
    fallback_net = "Jaringan Internet Publik" if is_id else "Public Internet Network"
    return fallback_loc, fallback_net


def get_location_from_ip(ip_str: str) -> str:
    """Backward compatible helper to get location string."""
    if not ip_str or is_private_ip(ip_str):
        return "Internal Corporate Network"
    loc, _net = get_location_and_network_from_ip(ip_str, lang="id")
    return loc


def format_timezone_aware_now(dt: datetime = None, lang: str = "id") -> str:
    """
    Format a datetime object cleanly in GitLab style.
    Example Indonesian: '02 Oktober 2026 16:25:00 WIB (UTC+07:00)'
    Example English: '02 October 2026 16:25:00 WIB (UTC+07:00)'
    """
    if dt is None:
        dt = timezone.now()

    current_tz = timezone.get_current_timezone()
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, current_tz)
    else:
        dt = dt.astimezone(current_tz)

    month_name = INDONESIAN_MONTHS.get(dt.month, dt.strftime("%B")) if lang == "id" else ENGLISH_MONTHS.get(dt.month, dt.strftime("%B"))
    tz_name = dt.strftime("%Z")  # e.g., 'WIB' or 'UTC'
    tz_offset = dt.strftime("%z")  # e.g., '+0700'
    
    if tz_offset and len(tz_offset) == 5:
        formatted_offset = f"UTC{tz_offset[:3]}:{tz_offset[3:]}"
    else:
        formatted_offset = "UTC"

    time_str = dt.strftime("%H:%M:%S")
    return f"{dt.day:02d} {month_name} {dt.year} {time_str} {tz_name} ({formatted_offset})"
