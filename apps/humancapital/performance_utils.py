# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Utils                                    ║
# ║  Type: Utility                                             ║
# ║  Purpose: Performance helpers, owner resolution, weights    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/performance_utils.py              ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from decimal import Decimal

from apps.humancapital.models import Employee
from apps.humancapital.models.employee_models import EmployeeLevel
from apps.humancapital.models.performance_kpi_models import PerformanceGroup


def _link_profile_person(profile, employee):
    """Persist UserProfile.person when we resolved employee by code/username."""
    if not profile or not employee or not employee.person_id:
        return
    if profile.person_id:
        return
    profile.person = employee.person
    profile.save()


def resolve_owner_employee(user, *, link_profile=True):
    """
    Map logged-in user to humancapital Employee.

    Resolution order:
    1. UserProfile.person → Employee
    2. User.username matches Employee.code
    3. Email local-part (before @) matches Employee.code
    """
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
            if link_profile:
                _link_profile_person(profile, employee)
            return employee

    return None


def owner_employee_label(employee):
    if not employee:
        return ""
    return employee.name or employee.code or str(employee)


def resolve_kpi_level_for_employee_level(employee_level):
    """Return KpiLevel for a humancapital EmployeeLevel, or None."""
    if not employee_level:
        return None
    mapping = getattr(employee_level, "kpi_mapping", None)
    if mapping and not mapping.deleted and mapping.status == 1:
        return mapping.kpi_level
    from apps.humancapital.models.performance_kpi_models import EmployeeLevelKpiMapping

    row = (
        EmployeeLevelKpiMapping.objects.filter(
            employee_level_id=employee_level.pk,
            deleted=False,
            status=1,
        )
        .select_related("kpi_level")
        .first()
    )
    return row.kpi_level if row else None


def resolve_kpi_level_for_employee_level_id(employee_level_id):
    if not employee_level_id:
        return None
    level = EmployeeLevel.objects.filter(pk=employee_level_id, deleted=False).first()
    return resolve_kpi_level_for_employee_level(level)


def get_active_performance_groups():
    return (
        PerformanceGroup.objects.filter(deleted=False, status=1)
        .select_related("performance_model")
        .order_by("performance_model__code", "sort_order", "code")
    )


def get_kpi_level_weight_rows(kpi_level=None):
    """Rows for KPI level bobot matrix in forms."""
    from apps.humancapital.forms.performance_forms import performance_group_choice_label
    from apps.humancapital.models.performance_kpi_models import KpiLevelGroupWeight

    existing = {}
    if kpi_level and kpi_level.pk:
        for weight in KpiLevelGroupWeight.objects.filter(
            kpi_level=kpi_level, deleted=False
        ).select_related("performance_group", "performance_group__performance_model"):
            existing[weight.performance_group_id] = weight

    rows = []
    for group in get_active_performance_groups():
        weight = existing.get(group.pk)
        rows.append(
            {
                "group": group,
                "group_label": performance_group_choice_label(group),
                "bobot": weight.bobot if weight else "",
                "weight_id": weight.pk if weight else None,
            }
        )
    return rows


def save_kpi_level_group_weights(kpi_level, post_data, user=None):
    """Persist bobot matrix from POST keys bobot_<group_id>."""
    from decimal import InvalidOperation

    from apps.humancapital.models.performance_kpi_models import KpiLevelGroupWeight

    saved = 0
    for group in get_active_performance_groups():
        raw = post_data.get(f"bobot_{group.pk}")
        if raw is None or str(raw).strip() == "":
            KpiLevelGroupWeight.objects.filter(
                kpi_level=kpi_level, performance_group=group, deleted=False
            ).update(deleted=True)
            continue
        try:
            bobot = Decimal(str(raw).strip())
        except (InvalidOperation, TypeError):
            continue
        weight, _ = KpiLevelGroupWeight.objects.get_or_create(
            kpi_level=kpi_level,
            performance_group=group,
            defaults={"bobot": bobot, "status": 1, "deleted": False},
        )
        weight.bobot = bobot
        weight.deleted = False
        weight.status = 1
        if user and user.is_authenticated:
            weight.uby = user
        weight.save()
        saved += 1
    return saved


def get_active_performance_models():
    from apps.humancapital.models.performance_kpi_models import PerformanceModel

    return PerformanceModel.objects.filter(deleted=False, status=1).order_by("code")


def resolve_model_weights_for_employee_level(employee_level):
    """Return dict performance_model_id -> weight (%) for an employee level."""
    if not employee_level:
        return {}
    from apps.humancapital.models.performance_kpi_models import (
        EmployeeLevelPaWeight,
        PaWeightModelWeight,
    )

    pa_weight = (
        EmployeeLevelPaWeight.objects.filter(
            employee_level_id=employee_level.pk, deleted=False, status=1
        ).first()
    )
    if not pa_weight:
        return {}
    return {
        mw.performance_model_id: mw.weight
        for mw in PaWeightModelWeight.objects.filter(
            pa_weight=pa_weight, deleted=False, status=1
        )
    }


def get_pa_weight_model_rows(pa_weight=None):
    """Rows for the per-model weight matrix in the PA weight form."""
    from apps.humancapital.models.performance_kpi_models import PaWeightModelWeight

    existing = {}
    if pa_weight and pa_weight.pk:
        for mw in PaWeightModelWeight.objects.filter(
            pa_weight=pa_weight, deleted=False
        ).select_related("performance_model"):
            existing[mw.performance_model_id] = mw

    rows = []
    for model in get_active_performance_models():
        mw = existing.get(model.pk)
        rows.append(
            {
                "model": model,
                "model_label": f"{model.code} — {model.name}" if model.name else model.code,
                "weight": mw.weight if mw else "",
            }
        )
    return rows


def save_pa_weight_model_weights(pa_weight, post_data, user=None):
    """Persist per-model weights from POST keys model_weight_<model_id>."""
    from decimal import InvalidOperation

    from apps.humancapital.models.performance_kpi_models import PaWeightModelWeight

    saved = 0
    for model in get_active_performance_models():
        raw = post_data.get(f"model_weight_{model.pk}")
        if raw is None or str(raw).strip() == "":
            PaWeightModelWeight.objects.filter(
                pa_weight=pa_weight, performance_model=model, deleted=False
            ).update(deleted=True)
            continue
        try:
            weight = Decimal(str(raw).strip())
        except (InvalidOperation, TypeError):
            continue
        mw, _ = PaWeightModelWeight.objects.get_or_create(
            pa_weight=pa_weight,
            performance_model=model,
            defaults={"weight": weight, "status": 1, "deleted": False},
        )
        mw.weight = weight
        mw.deleted = False
        mw.status = 1
        mw.name = f"{pa_weight.employee_level} / {model.code}"
        if user and getattr(user, "is_authenticated", False):
            mw.uby = user
        mw.save()
        saved += 1
    return saved


def resolve_group_weights_for_kpi_level(kpi_level):
    """Return dict performance_group_id -> bobot for a KPI level."""
    if not kpi_level:
        return {}
    from apps.humancapital.models.performance_kpi_models import KpiLevelGroupWeight

    return {
        w.performance_group_id: w.bobot
        for w in KpiLevelGroupWeight.objects.filter(
            kpi_level=kpi_level, deleted=False, status=1
        )
    }
