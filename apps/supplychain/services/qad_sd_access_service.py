"""
qad_sd_access_service.py
Role-based (CMS) access for the QAD Sales & Distribution pages and admin.

Each dataset maps to one CMS MenuItem under Supply Chain > Manufacturing >
Sales & Distribution (menu SC-QSD, seeded by migration
0106_seed_qad_sales_distribution_translations_and_menu).
A user can open the page when the menu, its parent menu, its module and its
application are all allowed for one of the user's roles, which is the same
rule the CMS sidebar uses. Superusers always pass.
"""

from apps.base.models.permission_models import CMSPermission
from apps.cms.models.menu_system_models import MenuItem

QAD_SD_PARENT_MENU_CODE = "SC-QSD"
QAD_SD_MENU_CODES = {
    "salesorder": "SC-QSD-SO",
    "deliveryorder": "SC-QSD-DO",
    "invoice": "SC-QSD-INV",
    "workorder": "SC-QSD-WO",
}
QAD_SD_DEFAULT_LABELS = {
    "parent": "Sales & Distribution",
    "salesorder": "Sales Orders",
    "deliveryorder": "Delivery Orders",
    "invoice": "Invoices",
    "workorder": "Work Orders",
}


def has_qad_sd_access(user, model_name):
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return False
    if user.is_superuser:
        return True

    cache = getattr(user, "_qad_sd_access_cache", None)
    if cache is None:
        cache = {}
        user._qad_sd_access_cache = cache
    if model_name not in cache:
        cache[model_name] = _resolve_menu_access(user, QAD_SD_MENU_CODES.get(model_name))
    return cache[model_name]


def qad_sd_access_map(user):
    return {model_name: has_qad_sd_access(user, model_name) for model_name in QAD_SD_MENU_CODES}


def qad_sd_menu_labels():
    """Menu texts as set in CMS (shortname, else name), so the admin sidebar follows the CMS menu."""
    keys = {QAD_SD_PARENT_MENU_CODE: "parent", **{code: key for key, code in QAD_SD_MENU_CODES.items()}}
    labels = dict(QAD_SD_DEFAULT_LABELS)
    menus = MenuItem.objects.filter(code__in=keys, deleted=False).values_list("code", "shortname", "name")
    for code, shortname, name in menus:
        labels[keys[code]] = shortname or name or labels[keys[code]]
    return labels


def _resolve_menu_access(user, menu_code):
    if not menu_code:
        return False
    menu = (
        MenuItem.objects.select_related("application", "module", "parent")
        .filter(code=menu_code, status=1, deleted=False)
        .first()
    )
    if menu is None:
        return False
    if menu.parent is not None and (menu.parent.status != 1 or menu.parent.deleted):
        return False
    levels = (
        ("application", menu.application),
        ("module", menu.module),
        ("menu", menu.parent),
        ("menu", menu),
    )
    return all(
        CMSPermission.has_permission(user, **{level: obj})
        for level, obj in levels
        if obj is not None
    )
