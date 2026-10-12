"""Shared role policy for Territory Management pages."""

from apps.humancapital.utils import get_user_assignment, get_user_site_id
from apps.humancapital.models.structure_models import Position


TITLE_NSM = "NSM"
TITLE_RM = "RM"
TITLE_AM = "AM"
TITLE_MR = "MR"

# Sales Admin groups that maintain the Region and Area Regency Matrix of a
# business (group name -> Business.code). Groups carry no Business FK.
REGION_MATRIX_ADMIN_GROUPS = {"TMBG Sales Admin": "TMBG"}


def region_matrix_admin_business_codes(user):
    """Business codes whose territory matrices this user maintains via group."""
    return {
        REGION_MATRIX_ADMIN_GROUPS[name]
        for name in user.groups.filter(
            name__in=REGION_MATRIX_ADMIN_GROUPS
        ).values_list("name", flat=True)
    }


def get_user_title_code(user):
    title = getattr(get_user_assignment(user), "title", None)
    return (getattr(title, "code", "") or "").strip().upper()


def has_full_territory_access(user):
    return user.is_superuser or user.is_staff or get_user_site_id(user) == 1


def get_user_assignment_position_scope(user):
    assignment = get_user_assignment(user)
    position = getattr(assignment, "position", None)
    if not position:
        return Position.objects.none()

    position_ids = {position.id}
    pending_ids = [position.id]
    while pending_ids:
        child_ids = Position.objects.filter(
            parent_id__in=pending_ids,
            deleted=False,
            status=1,
        ).values_list("id", flat=True)
        pending_ids = [position_id for position_id in child_ids if position_id not in position_ids]
        position_ids.update(pending_ids)

    return Position.objects.filter(id__in=position_ids, deleted=False, status=1)


def _has_role_access(user, allowed_titles):
    if user.is_superuser:
        return True
    title_code = get_user_title_code(user)
    if title_code in {TITLE_NSM, TITLE_RM, TITLE_AM, TITLE_MR}:
        return title_code in allowed_titles
    return has_full_territory_access(user)


def can_access_region_matrix(user):
    return bool(region_matrix_admin_business_codes(user)) or _has_role_access(
        user, {TITLE_NSM, TITLE_RM}
    )


def can_edit_region_matrix(user):
    return bool(region_matrix_admin_business_codes(user)) or _has_role_access(
        user, {TITLE_NSM}
    )


def can_access_area_matrix(user):
    return bool(region_matrix_admin_business_codes(user)) or _has_role_access(
        user, {TITLE_NSM, TITLE_RM}
    )


def can_edit_area_matrix(user):
    return can_access_area_matrix(user)


def can_manage_territory_assignments(user):
    return _has_role_access(user, {TITLE_NSM, TITLE_RM, TITLE_AM})


def can_view_territory_overview(user):
    return can_manage_territory_assignments(user)
