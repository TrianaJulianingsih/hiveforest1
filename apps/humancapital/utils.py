from django.db.models import Q
from django.utils.timezone import localdate

from django.contrib.auth.models import User
from django.db.models import Prefetch
from apps.humancapital.models.employee_models import Employee
from apps.humancapital.models.structure_models import Assignment


def get_user_person(user):
    try:
        return user.userprofile.person
    except:
        return None


def get_user_employee(user, select_related=True):
    """
    Get Employee object dari User.

    Args:
        user: django.contrib.auth.models.User instance
        select_related: bool, untuk optimize query

    Returns:
        apps.humancapital.models.Employee or None

    Example:
        employee = get_user_employee(request.user)
        if employee:
            print(employee.name)
    """
    # try:
    #     person = get_user_person(user)
    #     if not person:
    #         return None

    #     if select_related:
    #         return Employee.objects.select_related('person').get(person=person)
    #     else:
    #         return Employee.objects.get(person=person)
    # except Employee.DoesNotExist:
    #     return None
    try:
        qs = Employee.objects

        if select_related:
            qs = qs.select_related("user")

        return qs.get(user=user)
    except Employee.DoesNotExist:
        return None


def get_user_assignment(user, active_only=True, select_related=True):
    """
    Get Assignment object dari User (assignment pertama/terbaru).

    Args:
        user: django.contrib.auth.models.User instance
        active_only: bool, hanya assignment yang aktif (status=1, deleted=False)
        select_related: bool, untuk optimize query

    Returns:
        apps.humancapital.models.Assignment or None

    Example:
        assignment = get_user_assignment(request.user)
        if assignment:
            print(f"Position: {assignment.position.name}")
            print(f"Site: {assignment.site.name}")
    """
    try:
        employee = get_user_employee(user, select_related=False)
        if not employee:
            return None

        queryset = Assignment.objects.filter(employee=employee)

        if active_only:
            queryset = queryset.filter(status=1, deleted=False)

        if select_related:
            queryset = queryset.select_related(
                "employee", "employee__user", "position", "title", "site"
            )

        return queryset.order_by("-effective", "-id").first()
    except:
        return None

    assignments = Assignment.objects.filter(
        employee=employee,
        deleted=False,
        status=1,
    ).select_related("site", "position", "position__organization")

    today = localdate()
    current_assignment = (
        assignments.filter(
            Q(effective__isnull=True) | Q(effective__lte=today),
            Q(terminated__isnull=True) | Q(terminated__gte=today),
        )
        .order_by("-effective", "-pk")
        .first()
    )
    if current_assignment:
        return current_assignment

    return assignments.order_by("-effective", "-pk").first()


def get_user_assignments(user, active_only=True, select_related=True):
    try:
        employee = get_user_employee(user, select_related=False)
        if not employee:
            return Assignment.objects.none()

        queryset = Assignment.objects.filter(employee=employee)

        if active_only:
            queryset = queryset.filter(status=1, deleted=False)

        if select_related:
            queryset = queryset.select_related(
                "employee", "employee__user", "position", "title", "site"
            )

        return queryset.order_by("-effective", "-id")
    except:
        return Assignment.objects.none()


def get_user_site(user):
    assignment = get_user_assignment(user)
    if assignment and assignment.site:
        return assignment.site
    return None


# def get_user_site_id(user):
#     site = get_user_site(user)
#     return site.id if site else None
def get_user_site_id(user):
    assignment = get_user_assignment(user)
    return assignment.site_id if assignment else None


def get_user_position(user):
    assignment = get_user_assignment(user)
    if assignment:
        return assignment.position
    return None


# def get_user_organization(user):
#     position = get_user_position(user)
#     if position:
#         return position.organization
#     return None
def get_user_organization(user):
    assignment = get_user_assignment(user)
    position = assignment.position if assignment else None
    return position.organization if position else None


def get_user_assignment_info(user):
    """
    Get complete assignment info dict dari User.

    Args:
        user: django.contrib.auth.models.User instance

    Returns:
        dict dengan keys: user, person, employee, assignment, position, organization, site

    Example:
        info = get_user_assignment_info(request.user)
        print(info['position'].name)
        print(info['site'].name)
    """
    # person = get_user_person(user)
    # employee = get_user_employee(user) if person else None
    # assignment = get_user_assignment(user) if employee else None
    employee = get_user_employee(user)
    assignment = get_user_assignment(user)

    return {
        "user": user,
        # 'person': person,
        "employee": employee,
        "assignment": assignment,
        "position": assignment.position if assignment else None,
        "organization": (
            assignment.position.organization
            if assignment and assignment.position
            else None
        ),
        "site": assignment.site if assignment else None,
    }


def is_user_admin_or_manager(user):
    if user.is_superuser or user.is_staff:
        return True

    assignment = get_user_assignment(user)
    return assignment and assignment.title_id == 3


def prefetch_user_with_assignment(queryset):
    from django.db.models import Prefetch

    return queryset.prefetch_related(
        Prefetch(
            # 'userprofile__person__employee__assignment_set',
            "employee__assignment_set",
            queryset=Assignment.objects.select_related(
                "position", "title", "site"
            ).filter(status=1, deleted=False),
        )
    )


def resolve_user_employee(user, *, link_profile=True):
    if not user or not getattr(user, "is_authenticated", False):
        return None

    profile = getattr(user, "userprofile", None)
    base_qs = Employee.objects.filter(deleted=False).order_by("-status", "pk")

    if profile and profile.person_id:
        employee = base_qs.filter(person_id=profile.person_id).first()
        if employee:
            return employee

    candidates = []
    username = (user.username or "").strip()
    if username:
        candidates.append(username)
    email = (user.email or "").strip()
    if email and "@" in email:
        local = email.split("@", 1)[0].strip()
        if local and local not in candidates:
            candidates.append(local)

    for code in candidates:
        employee = base_qs.filter(code__iexact=code).first()
        if employee:
            if (
                link_profile
                and profile
                and employee.person_id
                and not profile.person_id
            ):
                profile.person = employee.person
                profile.save()
            return employee

    return None
