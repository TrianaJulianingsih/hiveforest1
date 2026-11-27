from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import json
import logging
from apps.base.services.system_log_service import SystemLogService
from apps.base.models.system_log_models import LogAction, LogStatus

logger = logging.getLogger("apps.base.click_log")


@csrf_exempt
@require_http_methods(["GET", "POST"])
def log_click(request):
    """
    Endpoint for non-blocking client-side user click and interaction logging.
    Captures menu clicks, button actions, tab switches, and UI events.
    Supports both POST payloads and GET telemetry parameters.
    """
    try:
        data = {}
        if request.method == "GET":
            data = dict(request.GET)
            # Unpack single-value lists from request.GET
            data = {k: (v[0] if isinstance(v, list) and len(v) == 1 else v) for k, v in data.items()}
        elif request.body:
            try:
                data = json.loads(request.body.decode("utf-8"))
            except Exception:
                data = dict(request.POST)
        elif request.POST:
            data = dict(request.POST)

        element_text = (data.get("element_text") or data.get("text") or "").strip()
        element_id = (data.get("element_id") or data.get("id") or "").strip()
        target_url = (data.get("target_url") or data.get("href") or "").strip()
        current_url = (data.get("current_url") or data.get("page_url") or request.META.get("HTTP_REFERER", "")).strip()
        module = data.get("module")
        feature = data.get("feature")
        description = data.get("description")
        metadata = data.get("metadata") or {}

        # If metadata is passed as string, parse it
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except Exception:
                metadata = {"raw": metadata}

        metadata.update({
            "element_id": element_id,
            "element_text": element_text,
            "target_url": target_url,
            "current_url": current_url,
            "element_tag": data.get("element_tag", ""),
            "element_class": data.get("element_class", ""),
        })

        if not module:
            # Infer module from current_url or target_url
            url_to_check = target_url or current_url or request.path
            for app_prefix in ["supplychain", "sales", "crm", "bom", "cms", "finance", "humancapital", "performance", "base", "admin"]:
                if f"/{app_prefix}/" in url_to_check:
                    module = app_prefix.upper()
                    break
            if not module:
                module = "UI_NAVIGATION"

        if not feature:
            feature = element_text or element_id or "UI Click"

        if not description:
            user_str = request.user.username if request.user.is_authenticated else "Anonymous User"
            action_desc = f"Clicked '{element_text}'" if element_text else f"Clicked element #{element_id}" if element_id else "Clicked UI element"
            dest_desc = f" leading to '{target_url}'" if target_url else ""
            page_desc = f" on page '{current_url}'" if current_url else ""
            description = f"{user_str} {action_desc}{dest_desc}{page_desc}."

        SystemLogService.log(
            request=request,
            action=LogAction.CLICK,
            module=module,
            feature=feature[:100],
            description=description,
            metadata=metadata,
            log_type="CLICK",
            status=LogStatus.SUCCESS,
        )

        return JsonResponse({"status": "success"})
    except Exception as exc:
        logger.exception("Error in log_click: %s", exc)
        return JsonResponse({"status": "error", "message": str(exc)}, status=200)  # Return 200 to not disturb client

