# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance KPI Services                            ║
# ║  Type: Service                                             ║
# ║  Purpose: Business logic for KPI scoring, weights, sections ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/services/performance_kpi_services.py║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.db.models import Prefetch, Q
from django.utils.translation import gettext_lazy as _

from apps.humancapital.models import Assignment, Employee
from apps.humancapital.models.performance_kpi_models import (
    EmployeePerformanceGoalEntry,
    PerformanceGoal,
    PerformanceGroup,
    PerformanceModel,
)
from apps.humancapital.performance_kpi_format import cap_score, resolve_measurement_unit
from apps.humancapital.performance_utils import (
    resolve_group_weights_for_kpi_level,
    resolve_kpi_level_for_employee_level,
    resolve_model_weights_for_employee_level,
)

MODEL_ORDER = ("IP", "SPC", "DCP")


def parse_metric_number(raw):
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    text = text.replace(",", "").rstrip("%").strip()
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def compute_final_score(target_raw, achievement_raw, unit=None):
    """Score (%) = achievement / target × 100, maximum 100%."""
    target = target_raw if isinstance(target_raw, Decimal) else parse_metric_number(target_raw)
    achievement = (
        achievement_raw if isinstance(achievement_raw, Decimal) else parse_metric_number(achievement_raw)
    )
    if target is None or achievement is None or target == 0:
        return None
    score = cap_score((achievement / target) * Decimal("100"))
    return score.quantize(Decimal("0.01")) if score is not None else None


def group_display_code(group):
    """IPFI → FI, SPCS → S (strip performance model prefix from group code)."""
    code = group.code or ""
    model_code = group.performance_model.code if group.performance_model_id else ""
    if model_code and code.upper().startswith(model_code.upper()):
        return code[len(model_code) :]
    return code


def _employee_position_ids(employee):
    return set(
        Assignment.objects.filter(
            employee=employee,
            deleted=False,
            status=1,
        ).values_list("position_id", flat=True)
    )


def goal_applies_to_employee(goal, employee, position_ids=None):
    if position_ids is None:
        position_ids = _employee_position_ids(employee)
    if goal.assigns_to_all:
        return True
    if goal.assignment_employees.filter(pk=employee.pk).exists():
        return True
    if position_ids and goal.assignment_positions.filter(pk__in=position_ids).exists():
        return True
    return False


def get_applicable_goals(employee, cycle_year):
    qs = (
        PerformanceGoal.objects.filter(
            deleted=False,
            status=1,
            cycle_year=cycle_year,
        )
        .select_related(
            "performance_group",
            "performance_group__performance_model",
            "data_source",
            "data_source__performance_group",
            "data_source__performance_group__performance_model",
        )
        .prefetch_related("assignment_positions", "assignment_employees")
        .order_by("code")
    )
    position_ids = _employee_position_ids(employee)
    return [g for g in qs if goal_applies_to_employee(g, employee, position_ids)]


def goal_performance_group(goal):
    return goal.get_performance_group()


def build_kpi_sections(cycle_year, applicable_goals):
    """
    Build ordered sections: model → groups → goals (like KPI spreadsheet).
    Shows all active groups under IP / SPC / DSC; goals filtered to applicable list.
    """
    applicable_ids = {g.pk for g in applicable_goals}
    goals_by_group = defaultdict(list)
    for goal in applicable_goals:
        group = goal_performance_group(goal)
        if group:
            goals_by_group[group.pk].append(goal)

    sections = []
    order_map = {code: idx for idx, code in enumerate(MODEL_ORDER)}

    models = (
        PerformanceModel.objects.filter(deleted=False, status=1)
        .prefetch_related(
            Prefetch(
                "groups",
                queryset=PerformanceGroup.objects.filter(deleted=False, status=1)
                .select_related("performance_model")
                .order_by("sort_order", "code"),
            )
        )
        .order_by("code")
    )
    models = sorted(models, key=lambda m: order_map.get(m.code, 99))

    for model in models:
        group_sections = []
        for group in model.groups.all():
            goals = sorted(goals_by_group.get(group.pk, []), key=lambda g: g.code)
            group_sections.append(
                {
                    "group": group,
                    "short_code": group_display_code(group),
                    "goals": goals,
                }
            )
        if group_sections:
            sections.append({"model": model, "groups": group_sections})

    ungrouped = sorted(
        [g for g in applicable_goals if not goal_performance_group(g)],
        key=lambda g: g.code,
    )
    if ungrouped:
        sections.append(
            {
                "model": None,
                "model_label": _("Other KPI"),
                "groups": [
                    {
                        "group": None,
                        "short_code": "—",
                        "goals": ungrouped,
                        "is_other": True,
                    }
                ],
            }
        )

    return sections


def load_entries(employee, cycle_year, goal_ids):
    entries = EmployeePerformanceGoalEntry.objects.filter(
        employee=employee,
        cycle_year=cycle_year,
        performance_goal_id__in=goal_ids,
        deleted=False,
    )
    return {e.performance_goal_id: e for e in entries}


def save_kpi_entries(employee, cycle_year, post_data, applicable_goals):
    saved = 0
    for goal in applicable_goals:
        prefix = f"goal_{goal.pk}_"
        target = goal.get_default_target()
        if goal.data_source_id and goal.data_source.value is not None:
            achievement = goal.data_source.value
        else:
            achievement_raw = (post_data.get(f"{prefix}achievement") or "").strip()
            achievement = parse_metric_number(achievement_raw)
        notes = (post_data.get(f"{prefix}notes") or "").strip()
        final_score = compute_final_score(
            target, achievement, resolve_measurement_unit(goal)
        )

        if achievement is None and not notes and final_score is None:
            existing = EmployeePerformanceGoalEntry.objects.filter(
                employee=employee,
                performance_goal=goal,
                cycle_year=cycle_year,
                deleted=False,
            ).first()
            if existing and existing.achievement is None and existing.final_score is None:
                continue
            if not existing:
                continue

        entry, _created = EmployeePerformanceGoalEntry.objects.get_or_create(
            employee=employee,
            performance_goal=goal,
            cycle_year=cycle_year,
            defaults={
                "name": goal.name or goal.code,
                "weight": goal.weight,
                "status": 1,
            },
        )
        entry.target = target
        entry.achievement = achievement
        entry.final_score = final_score
        entry.notes = notes
        entry.weight = goal.weight
        if not entry.name:
            entry.name = goal.name or goal.code
        entry.status = 1
        entry.save()
        saved += 1
    return saved


# ── Weighted aggregation (Opsi A: bobot perspektif dari KPI Level) ────────────

def _weighted_average(items):
    """items: list of (score, weight). Normalizes by total weight (auto-normalize).

    Falls back to a simple average when all weights are zero/missing.
    Returns Decimal or None when there is nothing scored.
    """
    scored = [(Decimal(s), Decimal(w or 0)) for s, w in items if s is not None]
    if not scored:
        return None
    total_w = sum(w for _, w in scored)
    if total_w > 0:
        return sum(s * w for s, w in scored) / total_w
    return sum(s for s, _ in scored) / Decimal(len(scored))


def resolve_employee_kpi_level(employee):
    """Employee → EmployeeLevel → (mapping) → KpiLevel."""
    level = getattr(employee, "employee_level", None)
    return resolve_kpi_level_for_employee_level(level)


def summarize_kpi(employee, sections):
    """Aggregate per-goal scores into perspective → model → final PA score.

    Requires each goal in ``sections`` to carry ``score_numeric`` (Decimal/None),
    set by the caller. Enriches each group block in place with:
      - ``bobot``: perspective weight from the KPI level (or None)
      - ``subtotal_score``: weighted average of goal scores within the group
      - ``contribution``: subtotal × bobot / 100

    Final PA score = weighted average of per-model scores, using the PA overall
    weights (per Performance Model) configured for the employee level.
    """
    kpi_level = resolve_employee_kpi_level(employee)
    group_weights = resolve_group_weights_for_kpi_level(kpi_level) if kpi_level else {}
    level = getattr(employee, "employee_level", None)
    model_weights = resolve_model_weights_for_employee_level(level)

    model_summaries = []
    final_items = []

    for section in sections:
        model = section.get("model")
        weighted_groups = []
        equal_groups = []

        for block in section.get("groups", []):
            group = block.get("group")
            scored_goals = [
                (getattr(goal, "score_numeric", None), goal.weight or 0)
                for goal in block.get("goals", [])
                if getattr(goal, "score_numeric", None) is not None
            ]
            subtotal = _weighted_average(scored_goals)
            bobot = group_weights.get(group.pk) if group else None
            block["subtotal_score"] = subtotal
            block["bobot"] = bobot

            if subtotal is not None:
                equal_groups.append((subtotal, Decimal("1")))
                if bobot:
                    block["contribution"] = subtotal * Decimal(bobot) / Decimal("100")
                    weighted_groups.append((subtotal, Decimal(bobot)))
                else:
                    block["contribution"] = None
            else:
                block["contribution"] = None

        # Model score: prefer bobot-weighted; fall back to equal weighting.
        model_score = (
            _weighted_average(weighted_groups)
            if weighted_groups
            else _weighted_average(equal_groups)
        )
        model_weight = model_weights.get(model.pk) if model else None
        model_summaries.append(
            {"model": model, "score": model_score, "weight": model_weight}
        )
        if model_score is not None and model_weight:
            final_items.append((model_score, Decimal(model_weight)))

    if final_items:
        final_score = _weighted_average(final_items)
    else:
        # No PA model weights → equal-weight all scored models.
        eq = [(s["score"], Decimal("1")) for s in model_summaries if s["score"] is not None]
        final_score = _weighted_average(eq) if eq else None

    return {
        "kpi_level": kpi_level,
        "model_weights": model_weights,
        "model_summaries": model_summaries,
        "final_score": final_score,
        "has_weights": bool(group_weights),
        "has_model_weights": bool(model_weights),
    }
