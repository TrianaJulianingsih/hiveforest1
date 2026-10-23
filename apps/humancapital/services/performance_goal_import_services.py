# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Goal Import Services                     ║
# ║  Type: Service                                             ║
# ║  Purpose: Excel template and import for Performance Goals   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/services/performance_goal_import_services.py║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from io import BytesIO

from django.utils import timezone
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.humancapital.models import Employee, Position
from apps.humancapital.models.performance_kpi_models import (
    PerformanceGoal,
    PerformanceGroup,
    PerformanceModel,
)

HEADER_FILL = PatternFill("solid", fgColor="2F5597")
HEADER_FONT = Font(bold=True, color="FFFFFF")

GOAL_COLUMNS = [
    ("kpi_id", "KPI ID", 14),
    ("key_performance_indicator", "Key Performance Indicator", 42),
    ("cycle_year", "Cycle Year", 12),
    ("performance_group_code", "Performance Group Code", 22),
    ("weight", "Weight (%)", 12),
    ("target", "Target", 16),
    ("measurement_unit", "Measurement Unit", 18),
    ("goal_type", "Goal Type", 12),
    ("description", "Description", 30),
    ("status", "Status", 10),
    ("owner_employee_code", "Owner Employee Code", 20),
    ("assignment_position_codes", "Assignment Position Codes", 28),
    ("assignment_employee_codes", "Assignment Employee Codes", 28),
]

EXAMPLE_ROWS = [
    [
        "FI.001",
        "Achieve profitable and sustainable growth through effective financial management",
        2026,
        "IPFI",
        30,
        1000000000,
        "rupiah",
        "fixed",
        "",
        "Active",
        "",
        "",
        "",
    ],
    [
        "FI.002",
        "Enhance operational excellence through digitalization initiatives",
        2026,
        "IPFI",
        20,
        95,
        "percent",
        "fixed",
        "",
        "Active",
        "",
        "",
        "",
    ],
    [
        "CR.001",
        "Expand market footprint and enhance value to customers",
        2026,
        "IPCR",
        25,
        100,
        "percent",
        "fixed",
        "",
        "Active",
        "",
        "",
        "",
    ],
    [
        "BP.001",
        "Improve internal process efficiency",
        2026,
        "IPBP",
        15,
        100,
        "percent",
        "fixed",
        "",
        "Active",
        "",
        "",
        "",
    ],
    [
        "LG.001",
        "Build sustainable organization through talent development",
        2026,
        "IPLG",
        10,
        100,
        "percent",
        "fixed",
        "",
        "Active",
        "",
        "",
        "",
    ],
]

NOTES = [
    "Required: KPI ID, Key Performance Indicator, Cycle Year, Performance Group Code, Weight, Target.",
    "Measurement Unit: percent | number | rupiah",
    "Goal Type: fixed | custom (default: fixed)",
    "Status: Active | Inactive (default: Active)",
    "Owner Employee Code: leave blank to use your employee record as owner.",
    "Assignment codes: pipe-separated (e.g. MGR001|DIR001). Leave blank = all employees.",
    "See sheet 'Reference' for valid Performance Model and Group codes.",
]


@dataclass
class GoalImportResult:
    ok: bool = True
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)


def _style_header_row(ws, col_count):
    for col in range(1, col_count + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT


def _autosize_columns(ws, widths):
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width


def build_goal_import_workbook() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Goals"

    headers = [label for _, label, _ in GOAL_COLUMNS]
    ws.append(headers)
    _style_header_row(ws, len(headers))

    for row in EXAMPLE_ROWS:
        ws.append(row)

    note_row = len(EXAMPLE_ROWS) + 3
    ws.cell(row=note_row, column=1, value="Notes:").font = Font(bold=True)
    for i, note in enumerate(NOTES, start=note_row + 1):
        ws.cell(row=i, column=1, value=note)

    _autosize_columns(ws, [w for _, _, w in GOAL_COLUMNS])

    ref = wb.create_sheet("Reference")
    ref.append(["Performance Model Code", "Performance Model Name"])
    ref.cell(row=1, column=1).font = Font(bold=True)
    ref.cell(row=1, column=2).font = Font(bold=True)
    for model in PerformanceModel.objects.filter(deleted=False, status=1).order_by("code"):
        ref.append([model.code, model.name])

    ref.append([])
    ref.append(["Performance Group Code", "Group Name", "Model Code"])
    header_row = ref.max_row
    ref.cell(row=header_row, column=1).font = Font(bold=True)
    ref.cell(row=header_row, column=2).font = Font(bold=True)
    ref.cell(row=header_row, column=3).font = Font(bold=True)
    for group in (
        PerformanceGroup.objects.filter(deleted=False, status=1)
        .select_related("performance_model")
        .order_by("performance_model__code", "sort_order", "code")
    ):
        ref.append(
            [
                group.code,
                group.name,
                group.performance_model.code if group.performance_model_id else "",
            ]
        )

    ref.column_dimensions["A"].width = 22
    ref.column_dimensions["B"].width = 40
    ref.column_dimensions["C"].width = 18

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell(row, idx, default=""):
    if idx >= len(row):
        return default
    val = row[idx]
    if val is None:
        return default
    return str(val).strip()


def _parse_decimal(raw, field_name, row_no):
    if raw in ("", None):
        return None
    try:
        return Decimal(str(raw).replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Row {row_no}: invalid {field_name} '{raw}'")


def _parse_status(raw):
    if not raw:
        return 1
    mapping = {"active": 1, "inactive": 0, "1": 1, "0": 0}
    key = str(raw).strip().lower()
    if key not in mapping:
        raise ValueError(f"Invalid status '{raw}' (use Active or Inactive)")
    return mapping[key]


def _parse_codes_pipe(raw):
    if not raw:
        return []
    return [c.strip() for c in str(raw).split("|") if c.strip()]


def import_performance_goals(uploaded_file, *, owner, user=None, update_existing=True):
    result = GoalImportResult()
    if not owner:
        result.ok = False
        result.errors.append("No employee record linked to your account (required as goal owner).")
        return result

    try:
        wb = load_workbook(uploaded_file, read_only=True, data_only=True)
    except Exception as exc:
        result.ok = False
        result.errors.append(f"Cannot read Excel file: {exc}")
        return result

    sheet_name = "Goals" if "Goals" in wb.sheetnames else wb.sheetnames[0]
    ws = wb[sheet_name]

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        result.errors.append("Empty worksheet.")
        result.ok = False
        return result

    header = [str(c or "").strip().lower() for c in rows[0]]
    col_map = {}
    for key, label, _ in GOAL_COLUMNS:
        target = label.lower()
        if target in header:
            col_map[key] = header.index(target)
        elif key.replace("_", " ") in header:
            col_map[key] = header.index(key.replace("_", " "))

    required = ["kpi_id", "key_performance_indicator", "cycle_year", "performance_group_code", "weight"]
    missing = [label for key, label, _ in GOAL_COLUMNS if key in required and key not in col_map]
    if missing:
        result.ok = False
        result.errors.append(f"Missing required columns: {', '.join(missing)}")
        return result

    group_by_code = {
        g.code.upper(): g
        for g in PerformanceGroup.objects.filter(deleted=False, status=1).select_related(
            "performance_model"
        )
    }

    for row_idx, row in enumerate(rows[1:], start=2):
        if not row or all(v is None or str(v).strip() == "" for v in row):
            continue
        first = str(row[0] or "").strip()
        if first.lower().startswith("notes"):
            break

        try:
            kpi_id = _cell(row, col_map["kpi_id"]).upper()
            name = _cell(row, col_map["key_performance_indicator"])
            if not kpi_id or not name:
                result.skipped += 1
                continue

            cycle_year = int(float(_cell(row, col_map["cycle_year"])))
            group_code = _cell(row, col_map["performance_group_code"]).upper()
            weight = _parse_decimal(_cell(row, col_map["weight"]), "weight", row_idx)
            if weight is None:
                raise ValueError(f"Row {row_idx}: weight is required")

            group = group_by_code.get(group_code)
            if not group:
                raise ValueError(f"Row {row_idx}: unknown performance group '{group_code}'")

            target_raw = _cell(row, col_map.get("target", -1), "")
            target = _parse_decimal(target_raw, "target", row_idx) if target_raw else None
            if target is None:
                raise ValueError(f"Row {row_idx}: target is required")

            unit_raw = _cell(row, col_map.get("measurement_unit", -1), "number").lower()
            valid_units = {c[0] for c in PerformanceGoal.MeasurementUnit.choices}
            if unit_raw not in valid_units:
                raise ValueError(
                    f"Row {row_idx}: invalid measurement unit '{unit_raw}' "
                    f"(use: {', '.join(sorted(valid_units))})"
                )

            goal_type_raw = _cell(row, col_map.get("goal_type", -1), "fixed").lower()
            valid_types = {c[0] for c in PerformanceGoal.GoalType.choices}
            if goal_type_raw not in valid_types:
                raise ValueError(f"Row {row_idx}: invalid goal type '{goal_type_raw}'")

            description = _cell(row, col_map.get("description", -1), "")
            status = _parse_status(_cell(row, col_map.get("status", -1), "Active"))

            row_owner = owner
            owner_code = _cell(row, col_map.get("owner_employee_code", -1), "")
            if owner_code:
                emp = Employee.objects.filter(code__iexact=owner_code, deleted=False).first()
                if not emp:
                    raise ValueError(f"Row {row_idx}: owner employee '{owner_code}' not found")
                row_owner = emp

            pos_codes = _parse_codes_pipe(_cell(row, col_map.get("assignment_position_codes", -1), ""))
            emp_codes = _parse_codes_pipe(_cell(row, col_map.get("assignment_employee_codes", -1), ""))

            positions = []
            for code in pos_codes:
                pos = Position.objects.filter(code__iexact=code, deleted=False).first()
                if not pos:
                    raise ValueError(f"Row {row_idx}: position '{code}' not found")
                positions.append(pos)

            assign_employees = []
            for code in emp_codes:
                emp = Employee.objects.filter(code__iexact=code, deleted=False).first()
                if not emp:
                    raise ValueError(f"Row {row_idx}: employee '{code}' not found")
                assign_employees.append(emp)

            existing = PerformanceGoal.objects.filter(
                cycle_year=cycle_year, code=kpi_id, deleted=False
            ).first()

            if existing and not update_existing:
                result.skipped += 1
                result.messages.append(f"Row {row_idx}: skipped existing {kpi_id}")
                continue

            defaults = {
                "name": name,
                "owner": row_owner,
                "performance_group": group,
                "weight": weight,
                "target": target,
                "measurement_unit": unit_raw,
                "goal_type": goal_type_raw,
                "description": description,
                "status": status,
                "deleted": False,
            }
            if user and getattr(user, "is_authenticated", False):
                defaults["uby"] = user

            if existing:
                for attr, val in defaults.items():
                    setattr(existing, attr, val)
                existing.uat = timezone.now()
                existing.save()
                goal = existing
                result.updated += 1
            else:
                goal = PerformanceGoal.objects.create(
                    code=kpi_id,
                    cycle_year=cycle_year,
                    **defaults,
                )
                result.created += 1

            goal.assignment_positions.set(positions)
            goal.assignment_employees.set(assign_employees)

        except Exception as exc:
            result.ok = False
            result.errors.append(str(exc))

    wb.close()
    if result.created or result.updated:
        result.messages.insert(
            0,
            f"Import finished: {result.created} created, {result.updated} updated, {result.skipped} skipped.",
        )
    elif not result.errors:
        result.messages.append("No data rows found to import.")
    return result
