"""KPI sheet lifecycle: create / copy, edit targets, fill scores, status changes."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Optional

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.humancapital.models import Assignment, Employee, EmployeeLevel, Position
from apps.humancapital.models.performance_kpi_models import (
    CoreValue,
    CoreValueBehavior,
    KpiItem,
    KpiPeriod,
    KpiPerspective,
    KpiSheet,
    KpiTemplate,
    LevelWeight,
)
from apps.humancapital.services.performance_scoring_services import (
    DISCIPLINARY_CHOICES,
    PROFICIENCY_BANDS,
    PROFICIENCY_UOM,
    SCORES,
    summarize,
)

Status = KpiSheet.Status
HUNDRED = Decimal("100")
BAND_FIELDS = tuple(f"band_{n}" for n in SCORES)
COPY_FIELDS = ("perspective_id", "objective", "code", "indicator", "uom", "weight") + BAND_FIELDS


# ── Organization: current position, superior, direct reports ─────────────────

MAX_ORG_DEPTH = 15  # guards against loops in Position.parent


def current_assignments():
    today = timezone.localdate()
    return Assignment.objects.filter(deleted=False, status=1, position__isnull=False).filter(
        Q(terminated__isnull=True) | Q(terminated__gte=today)
    )


def current_assignment(employee: Employee) -> Optional[Assignment]:
    return (
        current_assignments()
        .filter(employee=employee)
        .select_related("position", "position__organization", "title")
        .order_by("-effective", "-pk")
        .first()
    )


def _holders(position_ids) -> dict[int, set[int]]:
    """{position_id: {employee_id, ...}} of the current holders."""
    holders: dict[int, set[int]] = {}
    for pos_id, emp_id in current_assignments().filter(
        position_id__in=position_ids, employee__deleted=False
    ).values_list("position_id", "employee_id"):
        holders.setdefault(pos_id, set()).add(emp_id)
    return holders


def superiors_of(employee: Employee) -> list[Employee]:
    """Holders of the nearest filled position above the employee's current position."""
    assign = current_assignment(employee)
    position = assign.position if assign else None
    seen = set()
    for _depth in range(MAX_ORG_DEPTH):
        if position is None or position.parent_id is None or position.parent_id in seen:
            return []
        seen.add(position.parent_id)
        ids = _holders([position.parent_id]).get(position.parent_id, set()) - {employee.pk}
        if ids:
            return list(Employee.objects.filter(pk__in=ids).order_by("name"))
        position = Position.objects.filter(pk=position.parent_id).first()
    return []


def direct_reports(employee: Employee) -> list[Employee]:
    """Employees whose nearest superior is ``employee`` (vacant positions are skipped)."""
    my_positions = set(current_assignments().filter(employee=employee).values_list("position_id", flat=True))
    found: set[int] = set()
    frontier, seen = my_positions, set(my_positions)
    for _depth in range(MAX_ORG_DEPTH):
        children = set(
            Position.objects.filter(parent_id__in=frontier, deleted=False)
            .exclude(pk__in=seen)
            .values_list("pk", flat=True)
        )
        if not children:
            break
        seen |= children
        holders = _holders(children)
        for ids in holders.values():
            found |= ids
        frontier = children - set(holders)  # look below vacant positions only
    found.discard(employee.pk)
    return list(Employee.objects.filter(pk__in=found, deleted=False).select_related("employee_level").order_by("name"))


def is_superior_of(owner: Optional[Employee], employee: Employee) -> bool:
    return owner is not None and any(s.pk == owner.pk for s in superiors_of(employee))


# ── Access ────────────────────────────────────────────────────────────────────

# Role code for "OI HCD Application Admin" — only this role may manage / import KPI as HR.
HR_ROLE_CODE = "OIHCDAPPADM"


def is_hr(user) -> bool:
    """True if the user has the OI HCD Application Admin role (directly or via group)."""
    if not user or not user.is_authenticated:
        return False
    if getattr(user, "is_superuser", False):
        return True
    if user.has_perm("performance.manage_kpi"):
        return True
    from django.contrib.auth.models import Group
    from apps.base.models.permissions import Role

    groups = Group.objects.filter(user=user)
    return Role.objects.filter(code=HR_ROLE_CODE).filter(
        Q(user=user) | Q(group__in=groups)
    ).exists()


def period_for(year: int) -> Optional[KpiPeriod]:
    return KpiPeriod.objects.filter(year=year, deleted=False).first()


def windows(year: int, period: Optional[KpiPeriod] = None) -> dict:
    """Which employee actions the schedule of ``year`` allows today."""
    period = period if period is not None else period_for(year)
    today = timezone.localdate()
    return {
        "period": period,
        "plan_open": period is None or period.plan_open(today),
        "score_open": period is None or period.score_open(today),
    }


def sheet_permissions(user, sheet: KpiSheet, owner: Optional[Employee], *, superior: Optional[bool] = None) -> dict:
    """What ``user`` may do on ``sheet``.

    HR can do everything at any time. The direct superior may prepare draft targets and
    reviews (edits, approves or returns) submitted ones. The employee drafts, submits and
    scores. Drafting and scoring by employees / superiors follow the KPI period schedule;
    reviewing does not.
    """
    hr = is_hr(user)
    is_owner = owner is not None and owner.pk == sheet.employee_id
    if superior is None:
        superior = not is_owner and is_superior_of(owner, sheet.employee)
    win = windows(sheet.year)
    plan_ok = hr or win["plan_open"]
    score_ok = hr or win["score_open"]
    status = sheet.sheet_status
    reviewer = hr or superior
    return {
        "hr": hr,
        "is_owner": is_owner,
        "is_superior": superior,
        "plan_open": win["plan_open"],
        "score_open": win["score_open"],
        "period": win["period"],
        "can_view": reviewer or is_owner,
        "can_edit_plan": (status == Status.DRAFT and (hr or is_owner or superior) and plan_ok)
        or (status == Status.WAITING and reviewer),
        "can_submit_plan": status == Status.DRAFT and is_owner and not hr and plan_ok,
        # HR may approve straight from draft; the superior approves what was submitted.
        "can_approve": (hr and status in (Status.DRAFT, Status.WAITING))
        or (superior and status == Status.WAITING),
        "can_return": reviewer and status == Status.WAITING,
        "can_score": status == Status.ACTIVE and (hr or is_owner) and score_ok,
        "can_reopen": hr and status == Status.SUBMITTED,
        "can_unlock_targets": hr and status == Status.ACTIVE,
        "can_set_disciplinary": hr,
        "can_delete": hr,
        "can_cascade": (hr or is_owner) and plan_ok,
        "can_save_template": hr,
    }


# ── Employee data ─────────────────────────────────────────────────────────────

def employee_header(employee: Employee) -> dict:
    """Position / organization / level of the employee, as printed on the sheet."""
    assign = current_assignment(employee)
    pos = assign.position if assign else None
    org = pos.organization if pos else None
    level = employee.employee_level.name if employee.employee_level_id else ""
    if not level and assign and assign.title_id:
        level = assign.title.name
    return {
        "name": employee.name,
        "position": pos.name if pos else "",
        "department": org.name if org else "",
        "level": level,
    }


# Excel LEVEL abbreviations, e.g. "Sr. Manager" -> "senior manager".
LEVEL_WORDS = {
    "sr": "senior",
    "jr": "junior",
    "asst": "assistant",
    "mgr": "manager",
    "supv": "supervisor",
    "spv": "supervisor",
    "stf": "staff",
    "gm": "general manager",
    "vp": "vice president",
    "dir": "director",
}


def _norm_level(text: str) -> str:
    words = re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()).split()
    return " ".join(LEVEL_WORDS.get(w, w) for w in words)


def resolve_level(employee: Employee, level_text: str = "") -> Optional[EmployeeLevel]:
    """Employee master level first; else a level name such as the Excel LEVEL cell."""
    if employee.employee_level_id:
        return employee.employee_level
    wanted = _norm_level(level_text)
    if not wanted:
        return None
    for level in EmployeeLevel.objects.filter(deleted=False):
        names = (level.name, level.initial, level.shortname, level.code)
        if any(n and _norm_level(n) == wanted for n in names):
            return level
    return None


def level_weights(level) -> tuple[Decimal, Decimal]:
    row = None
    if level is not None:
        row = LevelWeight.objects.filter(employee_level=level, deleted=False).first()
    if row is None:
        return Decimal("80"), Decimal("20")
    return row.kpi_pct, row.value_pct


def active_perspectives():
    return list(KpiPerspective.objects.filter(deleted=False, status=1))


def active_core_values():
    return list(CoreValue.objects.filter(deleted=False, status=1))


def split_evenly(count: int) -> list[Decimal]:
    """100 split in ``count`` parts that sum to exactly 100 (last part takes the rest)."""
    if count <= 0:
        return []
    part = (HUNDRED / count).quantize(Decimal("0.01"))
    return [part] * (count - 1) + [HUNDRED - part * (count - 1)]


def core_value_items(sheet: KpiSheet, level, weights: Optional[dict] = None) -> list[KpiItem]:
    """Unsaved core value rows from the SPICA template of ``level``.

    ``weights`` ({core_value_id: weight}) keeps weights from a previous sheet.
    """
    values = active_core_values()
    behaviors = {}
    if level is not None:
        behaviors = dict(
            CoreValueBehavior.objects.filter(
                employee_level=level, deleted=False
            ).values_list("core_value_id", "behavior")
        )
    even = split_evenly(len(values))
    weights = weights or {}
    if values and sum(weights.get(v.pk, 0) for v in values) != HUNDRED:
        weights = {}
    return [
        KpiItem(
            sheet=sheet,
            item_type=KpiItem.ItemType.VALUE,
            core_value=value,
            sort_order=no,
            indicator=value.name or value.code,
            objective=(behaviors.get(value.pk) or "").strip(),
            uom=PROFICIENCY_UOM,
            weight=weights.get(value.pk, even[no - 1]),
            **{f"band_{n}": text for n, text in PROFICIENCY_BANDS.items()},
        )
        for no, value in enumerate(values, start=1)
    ]


# ── Create / copy ─────────────────────────────────────────────────────────────

def previous_sheet(employee: Employee, year: int) -> Optional[KpiSheet]:
    return (
        KpiSheet.objects.filter(employee=employee, year__lt=year, deleted=False)
        .order_by("-year")
        .first()
    )


@transaction.atomic
def create_sheet(
    employee: Employee,
    year: int,
    *,
    copy_from: Optional[KpiSheet] = None,
    template: Optional[KpiTemplate] = None,
) -> KpiSheet:
    """New draft sheet. KPI rows (targets only) come from ``copy_from`` (last year's or a
    colleague's sheet), from ``template``, or start empty.

    Core values always come from the current SPICA template of the employee's level.
    """
    own_history = copy_from is not None and copy_from.employee_id == employee.pk
    old_header = (copy_from.header or {}) if own_history else {}
    level = resolve_level(employee, old_header.get("level", ""))
    kpi_pct, value_pct = level_weights(level)
    # Current master data wins; last year's sheet fills the gaps (company, location, ...).
    header = {k: v for k, v in old_header.items() if k != "name"}
    header.update({k: v for k, v in employee_header(employee).items() if v})

    sheet = KpiSheet.objects.filter(employee=employee, year=year).first() or KpiSheet(
        employee=employee, year=year
    )
    sheet.deleted = False
    sheet.dat = None
    sheet.status = 1
    sheet.name = f"{employee.name} {year}"[:100]
    sheet.sheet_status = Status.DRAFT
    if copy_from is not None:
        sheet.source = KpiSheet.Source.COPY
    elif template is not None:
        sheet.source = KpiSheet.Source.TEMPLATE
    else:
        sheet.source = KpiSheet.Source.MANUAL
    sheet.source_file = None
    sheet.header = header
    sheet.kpi_pct, sheet.value_pct = kpi_pct, value_pct
    sheet.disciplinary_score = 0
    sheet.development_notes = ""
    sheet.hr_note = ""
    sheet.approved_at = sheet.submitted_at = None
    sheet.save()
    sheet.items.all().delete()

    items = []
    old_value_weights = {}
    source = copy_from if copy_from is not None else template
    if source is not None:
        for old in source.items.filter(deleted=False).order_by("item_type", "sort_order", "pk"):
            if old.item_type == KpiItem.ItemType.VALUE:
                if own_history:
                    old_value_weights[old.core_value_id] = old.weight or Decimal("0")
                continue
            item = KpiItem(sheet=sheet, item_type=KpiItem.ItemType.KPI, sort_order=old.sort_order)
            for field in COPY_FIELDS:
                setattr(item, field, getattr(old, field))
            # Keep the link to the superior's KPI when a cascaded row is copied forward.
            item.cascaded_from_id = old.cascaded_from_id if own_history else None
            items.append(item)
    items += core_value_items(sheet, level, old_value_weights)
    KpiItem.objects.bulk_create(items)
    refresh_totals(sheet)
    return sheet


def copy_all_from_previous_year(year: int) -> tuple[int, int]:
    """Draft sheets for ``year`` copied from ``year - 1`` for every employee without one.

    Returns (created, skipped_existing).
    """
    created = skipped = 0
    existing = set(
        KpiSheet.objects.filter(year=year, deleted=False).values_list("employee_id", flat=True)
    )
    sources = (
        KpiSheet.objects.filter(year=year - 1, deleted=False, employee__deleted=False)
        .select_related("employee", "employee__employee_level")
    )
    for src in sources:
        if src.employee_id in existing:
            skipped += 1
            continue
        create_sheet(src.employee, year, copy_from=src)
        created += 1
    return created, skipped


# ── Totals ────────────────────────────────────────────────────────────────────

def sheet_items(sheet: KpiSheet) -> list[KpiItem]:
    return list(
        sheet.items.filter(deleted=False)
        .select_related("perspective", "core_value", "cascaded_from__sheet__employee")
        .order_by("item_type", "perspective__sort_order", "perspective_id", "sort_order", "pk")
    )


def refresh_totals(sheet: KpiSheet, items: Optional[list] = None) -> dict:
    items = sheet_items(sheet) if items is None else items
    summary = summarize(sheet, items)
    sheet.final_score = summary["final_score"]
    sheet.rating = summary["rating"]
    sheet.save(update_fields=["final_score", "rating", "uat"])
    return summary


# ── Parsing helpers ───────────────────────────────────────────────────────────

def parse_decimal(raw) -> Optional[Decimal]:
    text = str(raw or "").strip().replace("%", "").replace(",", ".")
    if not text:
        return None
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def parse_score(raw) -> Optional[int]:
    text = str(raw or "").strip()
    return int(text) if text.isdigit() and int(text) in SCORES else None


def next_kpi_code(perspective: Optional[KpiPerspective], used: set[str]) -> str:
    prefix = (perspective.kpi_prefix or perspective.code) if perspective else "KPI"
    numbers = [
        int(m.group(1))
        for code in used
        if (m := re.fullmatch(rf"{re.escape(prefix)}\.(\d+)", code or ""))
    ]
    code = f"{prefix}.{(max(numbers) if numbers else 0) + 1:03d}"
    used.add(code)
    return code


# ── Targets (plan) ────────────────────────────────────────────────────────────

def _save_kpi_rows(existing: dict, post, new_item) -> None:
    """Save the KPI rows posted by the target editor.

    Rows are posted as ``row=<key>`` (an item id, or ``new…`` for added rows) plus
    ``<key>-<field>``; KPI rows of ``existing`` missing from the post are deleted.
    """
    # Inactive perspectives still resolve, so their existing rows keep their place.
    perspectives = {str(p.pk): p for p in KpiPerspective.objects.filter(deleted=False)}
    kept = set()
    used_codes = {it.code for it in existing.values() if it.code}
    last_objective = {}  # perspective id -> objective; a blank objective means "same as above"

    for order, key in enumerate(post.getlist("row"), start=1):
        item = existing.get(key) if not key.startswith("new") else None
        if item is not None and item.item_type != KpiItem.ItemType.KPI:
            continue
        indicator = (post.get(f"{key}-indicator") or "").strip()
        if not indicator:
            continue
        if item is None:
            item = new_item()
        item.perspective = perspectives.get(post.get(f"{key}-perspective") or "")
        item.sort_order = order
        item.indicator = indicator
        item.objective = (post.get(f"{key}-objective") or "").strip() or last_objective.get(
            item.perspective_id, ""
        )
        last_objective[item.perspective_id] = item.objective
        item.uom = (post.get(f"{key}-uom") or "").strip()[:40]
        item.weight = parse_decimal(post.get(f"{key}-weight"))
        for field in BAND_FIELDS:
            setattr(item, field, (post.get(f"{key}-{field}") or "").strip()[:255])
        item.code = (post.get(f"{key}-code") or "").strip()[:30] or next_kpi_code(
            item.perspective, used_codes
        )
        used_codes.add(item.code)
        item.save()
        kept.add(str(item.pk))

    for key, item in existing.items():
        if item.item_type == KpiItem.ItemType.KPI and key not in kept:
            item.delete()


@transaction.atomic
def save_plan(sheet: KpiSheet, post, *, hr: bool) -> None:
    """Save the target editor of a sheet: KPI rows, core value weights, notes."""
    existing = {str(it.pk): it for it in sheet.items.filter(deleted=False)}
    _save_kpi_rows(
        existing, post, lambda: KpiItem(sheet=sheet, item_type=KpiItem.ItemType.KPI, status=1)
    )
    for key, item in existing.items():
        if item.item_type == KpiItem.ItemType.VALUE:
            weight = parse_decimal(post.get(f"{key}-weight"))
            if weight is not None and weight != item.weight:
                item.weight = weight
                item.save(update_fields=["weight", "uat"])

    sheet.development_notes = (post.get("development_notes") or "").strip()
    fields = ["development_notes", "uat"]
    if hr:
        for field in ("kpi_pct", "value_pct"):
            value = parse_decimal(post.get(field))
            if value is not None:
                setattr(sheet, field, value)
                fields.append(field)
    sheet.save(update_fields=fields)
    refresh_totals(sheet)


def plan_errors(sheet: KpiSheet, items: list[KpiItem]) -> list[str]:
    """What still blocks the targets from being submitted / approved."""
    errors = []
    kpis = [it for it in items if it.item_type == KpiItem.ItemType.KPI]
    values = [it for it in items if it.item_type == KpiItem.ItemType.VALUE]
    if not kpis:
        errors.append(_("Add at least one KPI."))
    for it in kpis:
        label = it.code or it.indicator[:30]
        if not it.weight or it.weight <= 0:
            errors.append(_("%(kpi)s: weight is empty.") % {"kpi": label})
        if any(not getattr(it, f).strip() for f in BAND_FIELDS):
            errors.append(_("%(kpi)s: fill all 5 target bands.") % {"kpi": label})
        if not it.perspective_id:
            errors.append(_("%(kpi)s: choose a perspective.") % {"kpi": label})
    kpi_total = sum((it.weight or 0 for it in kpis), Decimal("0"))
    if kpis and kpi_total != HUNDRED:
        errors.append(_("Total KPI weight must be 100%% (now %(total)s%%).") % {"total": f"{kpi_total:g}"})
    value_total = sum((it.weight or 0 for it in values), Decimal("0"))
    if values and value_total != HUNDRED:
        errors.append(
            _("Total core value weight must be 100%% (now %(total)s%%).") % {"total": f"{value_total:g}"}
        )
    if sheet.kpi_pct + sheet.value_pct != HUNDRED:
        errors.append(_("KPI % + core value % must be 100."))
    return errors


# ── Scores ────────────────────────────────────────────────────────────────────

@transaction.atomic
def save_scores(sheet: KpiSheet, post, items: list[KpiItem]) -> None:
    for item in items:
        item.score = parse_score(post.get(f"{item.pk}-score"))
        item.notes = (post.get(f"{item.pk}-notes") or "").strip()[:500]
        item.save(update_fields=["score", "notes", "uat"])
    sheet.development_notes = (post.get("development_notes") or "").strip()
    sheet.save(update_fields=["development_notes", "uat"])
    refresh_totals(sheet, items)


def set_disciplinary(sheet: KpiSheet, raw) -> bool:
    allowed = {score for score, _label in DISCIPLINARY_CHOICES}
    text = str(raw or "").strip()
    if not text.isdigit() or int(text) not in allowed:
        return False
    sheet.disciplinary_score = int(text)
    sheet.save(update_fields=["disciplinary_score", "uat"])
    refresh_totals(sheet)
    return True


# ── Status changes ────────────────────────────────────────────────────────────

def change_status(sheet: KpiSheet, status: str, *, note: Optional[str] = None) -> None:
    sheet.sheet_status = status
    fields = ["sheet_status", "uat"]
    now = timezone.now()
    if status == Status.ACTIVE and sheet.approved_at is None:
        sheet.approved_at = now
        fields.append("approved_at")
    if status == Status.SUBMITTED:
        sheet.submitted_at = now
        fields.append("submitted_at")
    if status == Status.DRAFT:
        sheet.approved_at = None
        fields.append("approved_at")
    if note is not None:
        sheet.hr_note = note.strip()
        fields.append("hr_note")
    sheet.save(update_fields=fields)


# ── Copy sources for a new sheet ──────────────────────────────────────────────

def colleague_sheets(employee: Employee, year: int, limit: int = 30) -> list[KpiSheet]:
    """Sheets of colleagues to copy from: holders of a position with the same name, or of a
    sibling position (same parent). Their sheet of ``year`` if it exists, else the latest."""
    assign = current_assignment(employee)
    if assign is None:
        return []
    pos = assign.position
    positions = Q(position__name__iexact=pos.name)
    if pos.parent_id:
        positions |= Q(position__parent_id=pos.parent_id)
    colleague_ids = set(
        current_assignments().filter(positions).exclude(employee=employee).values_list("employee_id", flat=True)
    )
    best: dict[int, KpiSheet] = {}
    sheets = (
        KpiSheet.objects.filter(
            employee_id__in=colleague_ids, year__lte=year, deleted=False, items__item_type="kpi"
        )
        .select_related("employee")
        .distinct()
        .order_by("employee__name", "-year")
    )
    for sheet in sheets:
        best.setdefault(sheet.employee_id, sheet)
    return list(best.values())[:limit]


def templates_for(employee: Employee) -> tuple[list[KpiTemplate], list[KpiTemplate]]:
    """(suggested, others): suggested ones match the employee's current position or level,
    or are not tied to any position / level."""
    assign = current_assignment(employee)
    position_id = assign.position_id if assign else None
    suggested, others = [], []
    templates = (
        KpiTemplate.objects.filter(deleted=False, status=1)
        .prefetch_related("positions", "employee_levels")
        .order_by("name")
    )
    for tpl in templates:
        pos_ids = {p.pk for p in tpl.positions.all()}
        level_ids = {lv.pk for lv in tpl.employee_levels.all()}
        match = (
            position_id in pos_ids
            or employee.employee_level_id in level_ids
            or (not pos_ids and not level_ids)
        )
        (suggested if match else others).append(tpl)
    return suggested, others


# ── Templates ─────────────────────────────────────────────────────────────────

@transaction.atomic
def save_template(template: KpiTemplate, post) -> None:
    template.name = (post.get("name") or "").strip()[:100] or template.name or _("KPI template")
    template.description = (post.get("description") or "").strip()[:255]
    template.status = 1 if post.get("active") == "on" else 0
    template.save()
    template.positions.set([int(v) for v in post.getlist("positions") if str(v).isdigit()])
    template.employee_levels.set([int(v) for v in post.getlist("employee_levels") if str(v).isdigit()])
    existing = {str(it.pk): it for it in template.items.filter(deleted=False)}
    _save_kpi_rows(
        existing, post, lambda: KpiItem(template=template, item_type=KpiItem.ItemType.KPI, status=1)
    )


@transaction.atomic
def template_from_sheet(sheet: KpiSheet) -> KpiTemplate:
    """A template with the KPI rows of ``sheet``, tied to the employee's current position."""
    assign = current_assignment(sheet.employee)
    label = (assign.position.name if assign else "") or sheet.employee.name
    template = KpiTemplate.objects.create(
        name=f"{label} {sheet.year}"[:100],
        description=f"From the KPI of {sheet.employee.name} {sheet.year}"[:255],
        status=1,
    )
    if assign is not None:
        template.positions.add(assign.position)
    rows = []
    for old in sheet.items.filter(deleted=False, item_type=KpiItem.ItemType.KPI).order_by("sort_order", "pk"):
        item = KpiItem(template=template, item_type=KpiItem.ItemType.KPI, sort_order=old.sort_order, status=1)
        for field in COPY_FIELDS:
            setattr(item, field, getattr(old, field))
        rows.append(item)
    KpiItem.objects.bulk_create(rows)
    return template


# ── Cascade ───────────────────────────────────────────────────────────────────

@transaction.atomic
def cascade_items(items: list, employees: list, year: int) -> dict:
    """Copy the superior's KPI rows into the draft sheets of ``employees`` for ``year``.

    A missing sheet is created blank; sheets past target setting are skipped; rows already
    cascaded are not added twice. The weight is left empty for the subordinate to set.
    """
    result = {"added": 0, "sheets": 0, "created": 0, "skipped": []}
    for employee in employees:
        sheet = KpiSheet.objects.filter(employee=employee, year=year, deleted=False).first()
        if sheet is None:
            sheet = create_sheet(employee, year)
            result["created"] += 1
        if sheet.sheet_status != Status.DRAFT:
            result["skipped"].append(employee.name)
            continue
        current = list(sheet.items.filter(deleted=False))
        done = {it.cascaded_from_id for it in current if it.cascaded_from_id}
        used_codes = {it.code for it in current if it.code}
        order = max((it.sort_order for it in current if it.item_type == KpiItem.ItemType.KPI), default=0)
        added = 0
        for src in items:
            if src.pk in done:
                continue
            order += 1
            item = KpiItem(
                sheet=sheet, item_type=KpiItem.ItemType.KPI, sort_order=order, cascaded_from=src, status=1
            )
            for field in COPY_FIELDS:
                setattr(item, field, getattr(src, field))
            item.weight = None
            item.code = next_kpi_code(src.perspective, used_codes)
            item.save()
            added += 1
        if added:
            result["added"] += added
            result["sheets"] += 1
            refresh_totals(sheet)
    return result


# ── Schedule follow-up ────────────────────────────────────────────────────────

def overdue_filter(year: int) -> Optional[Q]:
    """Q for sheets of ``year`` that missed a deadline, or None when no deadline passed."""
    period = period_for(year)
    if period is None:
        return None
    today = timezone.localdate()
    cond = None
    if period.plan_end and today > period.plan_end:
        cond = Q(sheet_status=Status.DRAFT)
    if period.score_end and today > period.score_end:
        late_scores = Q(sheet_status__in=[Status.WAITING, Status.ACTIVE])
        cond = late_scores if cond is None else cond | late_scores
    return cond
