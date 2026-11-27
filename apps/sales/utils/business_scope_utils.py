from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Q
from django.utils import timezone

# Shared with apps/sales/views/sellingout_reports_views.py (business is not stored
# directly on Assignment - the territory structure links an assignment's position
# organization to a region, and the region owns the business).


def _text_or(value, fallback):
    for candidate in (value, fallback):
        text = str(candidate or "").strip()
        if text:
            return text
    return ""


def business_choices():
    """(id, label) pairs for active business units (TMBG/CIBG), ordered by code."""
    from apps.humancapital.models.business_models import Business

    return [
        (business_id, _text_or(code, name))
        for business_id, code, name in Business.objects.filter(deleted=False, status=1)
        .order_by("code")
        .values_list("id", "code", "name")
    ]


def get_allowed_business_ids(user):
    """Business IDs (as strings) the given user may view. None = unrestricted (superuser)."""
    all_business_ids = {str(business_id) for business_id, _ in business_choices()}
    if user.is_superuser:
        return None

    # A Business scope set on any of the user's roles (Role > Data Access) overrides the HR assignment below.
    from apps.base.utils.data_scope_utils import UNSET, role_business_scope

    role_scope = role_business_scope(user)
    if role_scope is None:
        return all_business_ids
    if role_scope is not UNSET:
        return {str(business_id) for business_id in role_scope} & all_business_ids

    try:
        person_id = user.userprofile.person_id
    except (AttributeError, ObjectDoesNotExist):
        return set()

    if not person_id:
        return set()

    from apps.humancapital.models.structure_models import Assignment
    from apps.sales.models.territory_models import SalesRegion

    today = timezone.localdate()
    active_date_filter = (Q(effective__isnull=True) | Q(effective__lte=today)) & (
        Q(terminated__isnull=True) | Q(terminated__gte=today)
    )

    assignments = Assignment.objects.filter(
        employee__person_id=person_id, status=1, deleted=False
    ).filter(active_date_filter)
    organization_ids = assignments.exclude(
        position__organization_id__isnull=True
    ).values_list("position__organization_id", flat=True)

    business_ids = {
        str(business_id)
        for business_id in SalesRegion.objects.filter(
            position__organization_id__in=organization_ids,
            status=1,
            deleted=False,
            business_id__in=all_business_ids,
        )
        .filter(active_date_filter)
        .exclude(business_id__isnull=True)
        .values_list("business_id", flat=True)
        .distinct()
    }

    # AM/MR positions sit in a different organization than the NSM position a
    # SalesRegion points to, so also walk Position.parent up to a region.
    # Missing or ambiguous hierarchies grant nothing.
    from apps.sales.views.product_assignment_views import _position_business_map

    position_ids = list(
        assignments.exclude(position_id__isnull=True).values_list("position_id", flat=True)
    )
    for mapping in _position_business_map(position_ids).values():
        if mapping["status"] == "ok" and str(mapping["business_id"]) in all_business_ids:
            business_ids.add(str(mapping["business_id"]))

    return business_ids


def apply_business_scope(queryset, allowed_business_ids, field="business_id"):
    """Restrict queryset by allowed_business_ids. None = unrestricted; empty set = none()."""
    if allowed_business_ids is None:
        return queryset
    business_ids = sorted(int(value) for value in allowed_business_ids)
    if not business_ids:
        return queryset.none()
    return queryset.filter(**{f"{field}__in": business_ids})
