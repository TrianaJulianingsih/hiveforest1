from django import template

from apps.supplychain.services.qad_sd_access_service import qad_sd_access_map, qad_sd_menu_labels

register = template.Library()


@register.simple_tag
def qad_sd_access(user):
    """{% qad_sd_access user as qad_sd %} -> {"salesorder": bool, "deliveryorder": bool, "invoice": bool, "workorder": bool}"""
    return qad_sd_access_map(user)


@register.simple_tag
def qad_sd_labels():
    """{% qad_sd_labels as qad_sd_label %} -> {"parent": str, "salesorder": str, ...} from the CMS menu items"""
    return qad_sd_menu_labels()
