from django import template

from apps.humancapital.views.orgm_views import COMPANY_ORG_STYLE

register = template.Library()


@register.filter
def org_style(org):
    """Inline colour vars for an organization: the company in its brand colour, others a stable hue."""
    if org is not None and org.pk and not org.parent_id:
        return COMPANY_ORG_STYLE
    return f"--org-h:{((getattr(org, 'pk', None) or 0) * 47) % 360}"
