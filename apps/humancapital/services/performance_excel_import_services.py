"""Import the Performance Appraisal workbook (one sheet per employee) into KpiSheet.

Expected layout (HR template, e.g. 2026_KPI_Setiadji.xlsx)::

    B2  PERFORMANCE APPRAISAL 2026      B3 company
    C4  name        J4 position (JABATAN)
    C5  location    J5 level
    C6  department  J6 period (year)
    row 8/9 header, data from row 10:
      B  perspective header ("FINANCIAL") or letter (F/C/BP/LG) | value name
      C  strategic objective | behavior
      E  KPI ID   F indicator   G UoM   H weight (0.15 = 15%)
      I..M target bands 5..1   N achievement   P notes (Keterangan)
    "INDIVIDUAL PERFORMANCE (80%)" closes the KPI block, "SPICA CORE VALUE (20%)" the
    core values; "DISCIPLINARY" and "Saran Pengembangan" follow.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any, BinaryIO, Optional

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from openpyxl import load_workbook

from apps.humancapital.models import Employee, EmployeeLevel
from apps.humancapital.models.performance_kpi_models import (
    CoreValue,
    CoreValueBehavior,
    KpiItem,
    KpiPerspective,
    KpiSheet,
)
from apps.humancapital.services.performance_scoring_services import PROFICIENCY_BANDS, PROFICIENCY_UOM
from apps.humancapital.services.performance_sheets_services import (
    employee_header,
    level_weights,
    refresh_totals,
    resolve_level,
)

FIRST_DATA_ROW = 10
LAST_DATA_ROW = 120

# Rows that only close a block or hold totals.
SKIP_PREFIXES = ("TOTAL KPI", "TOTAL SPICA", "RENTANG NILAI")

@dataclass
class ImportResult:
    messages: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    sheet_ids: list[int] = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors


# ── Cell helpers ──────────────────────────────────────────────────────────────

def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _band(cell) -> str:
    """Target band text as shown in Excel: 1 in a % formatted cell is "100%"."""
    value = cell.value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "%" in (cell.number_format or ""):
            return f"{Decimal(str(value)) * 100:g}%"
        return _text(value)
    return " ".join(_text(value).split())


def _norm(value: Any) -> str:
    return " ".join(re.sub(r"[^A-Z0-9& ]+", " ", _text(value).upper()).split())


def _decimal(value: Any) -> Optional[Decimal]:
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    raw = _text(value).replace("%", "").replace(",", ".")
    if not raw or raw.startswith("="):
        return None
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        return None


def _weight_pct(value: Any) -> Optional[Decimal]:
    """0.15 -> 15.00 ; 15 -> 15.00"""
    num = _decimal(value)
    if num is None:
        return None
    if num <= 1:
        num *= 100
    return num.quantize(Decimal("0.01"))


def _label_pct(label: str) -> Optional[Decimal]:
    """'INDIVIDUAL PERFORMANCE (80%)' -> Decimal('80')."""
    match = re.search(r"\((\d+(?:[.,]\d+)?)\s*%?\)", label or "")
    return Decimal(match.group(1).replace(",", ".")) if match else None


def _score(value: Any) -> Optional[int]:
    num = _decimal(value)
    if num is None or num != num.to_integral_value():
        return None
    return int(num) if int(num) in (1, 2, 3, 4, 5) else None


# ── Lookups ───────────────────────────────────────────────────────────────────

def match_employee(name: str) -> tuple[Optional[Employee], str]:
    """Exact (case-insensitive) name match; partial matches are too risky."""
    name = " ".join(_text(name).split())
    if not name:
        return None, "NAME is empty"
    matches = list(
        Employee.objects.filter(deleted=False)
        .filter(Q(name__iexact=name) | Q(person__name__iexact=name))
        .select_related("employee_level")
        .distinct()[:2]
    )
    if len(matches) == 1:
        return matches[0], ""
    if matches:
        return None, f"more than one employee named '{name}'; import this sheet for a chosen employee"
    return None, f"no employee named '{name}'; import this sheet for a chosen employee"


class _Lookup:
    """Perspectives and core values by name / code (loaded once per import)."""

    def __init__(self):
        self.perspectives = list(KpiPerspective.objects.filter(deleted=False))
        self.values = list(CoreValue.objects.filter(deleted=False))

    def perspective(self, label: str = "", letter: str = "") -> Optional[KpiPerspective]:
        letter = _norm(letter)
        if letter:
            for p in self.perspectives:
                if _norm(p.code) == letter:
                    return p
        label = _norm(label)
        if not label:
            return None
        for p in self.perspectives:
            name = _norm(p.name).replace(" PERSPECTIVE", "")
            if name and (name == label or name.startswith(label) or label.startswith(name)):
                return p
        return None

    def core_value(self, name: str) -> Optional[CoreValue]:
        name = _norm(name)
        for v in self.values:
            if name in (_norm(v.name), _norm(v.code)):
                return v
        return None


# ── Sheet parsing ─────────────────────────────────────────────────────────────

def is_appraisal_sheet(ws) -> bool:
    for row in ws.iter_rows(min_row=1, max_row=8, min_col=2, max_col=4, values_only=True):
        if any(cell and "PERFORMANCE APPRAISAL" in str(cell).upper() for cell in row):
            return True
    return "NAME" in _text(ws.cell(4, 2).value).upper()


def parse_header(ws) -> dict:
    period = ws.cell(6, 10).value
    digits = re.findall(r"\d{4}", _text(period))
    return {
        "company": _text(ws.cell(3, 2).value),
        "name": " ".join(_text(ws.cell(4, 3).value).split()),
        "position": _text(ws.cell(4, 10).value),
        "location": _text(ws.cell(5, 3).value),
        "level": _text(ws.cell(5, 10).value),
        "department": _text(ws.cell(6, 3).value),
        "year": int(digits[0]) if digits else None,
    }


def parse_rows(ws, lookup: _Lookup) -> dict:
    """KPI rows, core value rows and sheet values found in the worksheet."""
    out = {"kpi": [], "value": [], "kpi_pct": None, "value_pct": None,
           "disciplinary_weight": None, "development_notes": "", "warnings": []}
    mode = "kpi"
    perspective = None
    section_label = ""
    objective = ""
    last_row = min(ws.max_row or LAST_DATA_ROW, LAST_DATA_ROW)

    for r in range(FIRST_DATA_ROW, last_row + 1):
        cell = lambda col: ws.cell(r, col).value  # noqa: E731
        b, c, e, f = _text(cell(2)), _text(cell(3)), _text(cell(5)), _text(cell(6))
        b_norm = _norm(b)

        if b_norm.startswith("SARAN PENGEMBANGAN"):
            notes = [c] + [_text(ws.cell(r + k, 2).value) for k in (1, 2)]
            out["development_notes"] = next((n for n in notes if n), "")
            break
        if b_norm.startswith("INDIVIDUAL PERFORMANCE"):
            out["kpi_pct"] = _label_pct(b)
            mode = "value"
            continue
        if b_norm.startswith("SPICA CORE VALUE"):
            out["value_pct"] = _label_pct(b)
            mode = "after"
            continue
        if b_norm.startswith("DISCIPLINARY"):
            mode = "disciplinary"
            continue
        if any(b_norm.startswith(p) for p in SKIP_PREFIXES):
            continue

        if mode == "disciplinary":
            weight = _weight_pct(cell(8))
            if weight is not None:
                out["disciplinary_weight"] = weight
            continue

        if mode == "kpi":
            if b and not (c or e or f):
                # Perspective header row: "FINANCIAL", "CUSTOMER", ...
                section_label = b
                perspective = lookup.perspective(label=b)
                objective = ""
                continue
            if b and c:
                objective = c.strip()
                found = lookup.perspective(letter=b)
                if found:
                    perspective = found
            if not (e or f):
                continue
            if perspective is None:
                out["warnings"].append(f"row {r}: perspective '{section_label or b}' not found")
            out["kpi"].append({
                "perspective": perspective,
                "objective": objective,
                "code": e[:30],
                "indicator": f or e,
                "uom": " ".join(_text(cell(7)).split())[:40],
                "weight": _weight_pct(cell(8)),
                **{f"band_{n}": _band(ws.cell(r, col))[:255] for n, col in zip((5, 4, 3, 2, 1), range(9, 14))},
                "score": _score(cell(14)),
                "notes": _text(cell(16))[:500],
            })
        elif mode == "value" and b and _decimal(cell(8)) is not None:
            value = lookup.core_value(b)
            if value is None:
                out["warnings"].append(f"core value '{b}' is not in SPICA Core Values settings")
            out["value"].append({
                "core_value": value,
                "indicator": value.name if value else b,
                "objective": c.strip(),
                "weight": _weight_pct(cell(8)),
                "score": _score(cell(14)),
                "notes": _text(cell(16))[:500],
            })
    return out


# ── Import ────────────────────────────────────────────────────────────────────

def has_employee_input(sheet: KpiSheet) -> bool:
    if sheet.sheet_status == KpiSheet.Status.SUBMITTED:
        return True
    return sheet.items.filter(deleted=False, score__isnull=False).exists()


def _template_behaviors(level: Optional[EmployeeLevel], rows: list[dict], result: ImportResult) -> dict:
    """{core_value_id: behavior} for the level; empty template entries are filled from the Excel."""
    if level is None:
        return {}
    existing = {
        b.core_value_id: b
        for b in CoreValueBehavior.objects.filter(employee_level=level, deleted=False)
    }
    added = 0
    for row in rows:
        value, text = row["core_value"], row["objective"]
        if value is None or not text:
            continue
        current = existing.get(value.pk)
        if current is None:
            existing[value.pk] = CoreValueBehavior.objects.create(
                core_value=value, employee_level=level, behavior=text, status=1
            )
            added += 1
        elif not current.behavior.strip():
            current.behavior = text
            current.save(update_fields=["behavior", "uat"])
            added += 1
    if added:
        result.messages.append(
            f"SPICA template of level '{level.name}': {added} behavior(s) filled from this Excel."
        )
    return {vid: b.behavior for vid, b in existing.items() if b.behavior.strip()}


def _import_worksheet(ws, *, file_bytes, filename, overwrite, result, employee, lookup) -> None:
    header = parse_header(ws)
    year = header.pop("year")
    if not year:
        result.errors.append(f"Sheet '{ws.title}': PERIOD (cell J6) is empty.")
        return

    if employee is None:
        employee, reason = match_employee(header["name"])
        if employee is None:
            result.errors.append(f"Sheet '{ws.title}': {reason}.")
            return
    elif header["name"] and header["name"].lower() not in {
        (employee.name or "").lower(),
        (getattr(employee.person, "name", "") or "").lower() if employee.person_id else "",
    }:
        result.messages.append(
            f"Sheet '{ws.title}': NAME '{header['name']}' differs from the chosen employee "
            f"'{employee.name}'; imported to the chosen employee."
        )

    parsed = parse_rows(ws, lookup)
    if not parsed["kpi"]:
        result.errors.append(f"Sheet '{ws.title}': no KPI rows found.")
        return
    for warning in parsed["warnings"][:5]:
        result.messages.append(f"Sheet '{ws.title}': {warning}.")

    sheet = KpiSheet.objects.filter(employee=employee, year=year).first()
    if sheet and not sheet.deleted and has_employee_input(sheet) and not overwrite:
        result.errors.append(
            f"{employee.name} {year}: scores are already filled or submitted. "
            "Tick 'Overwrite' to replace them with this Excel."
        )
        return

    level = resolve_level(employee, header.get("level", ""))
    behaviors = _template_behaviors(level, parsed["value"], result)
    level_kpi, level_value = level_weights(level)

    sheet = sheet or KpiSheet(employee=employee, year=year)
    sheet.deleted = False
    sheet.dat = None
    sheet.status = 1
    sheet.name = f"{employee.name} {year}"[:100]
    sheet.sheet_status = KpiSheet.Status.ACTIVE
    sheet.source = KpiSheet.Source.IMPORT
    sheet.header = {**employee_header(employee), **{k: v for k, v in header.items() if v}}
    sheet.kpi_pct = parsed["kpi_pct"] or level_kpi
    sheet.value_pct = parsed["value_pct"] or level_value
    if parsed["disciplinary_weight"] is not None:
        sheet.disciplinary_weight_pct = parsed["disciplinary_weight"]
    sheet.disciplinary_score = 0
    sheet.development_notes = parsed["development_notes"]
    sheet.hr_note = ""
    sheet.approved_at = timezone.now()
    sheet.submitted_at = None
    sheet.save()
    sheet.source_file.save(filename or f"{ws.title}.xlsx", ContentFile(file_bytes), save=True)

    sheet.items.all().delete()
    items = [
        KpiItem(sheet=sheet, item_type=KpiItem.ItemType.KPI, sort_order=no, status=1, **row)
        for no, row in enumerate(parsed["kpi"], start=1)
    ]
    for no, row in enumerate(parsed["value"], start=1):
        value = row["core_value"]
        if value is not None and behaviors.get(value.pk):
            row = {**row, "objective": behaviors[value.pk]}
        items.append(
            KpiItem(
                sheet=sheet,
                item_type=KpiItem.ItemType.VALUE,
                sort_order=no,
                status=1,
                uom=PROFICIENCY_UOM,
                **{f"band_{n}": text for n, text in PROFICIENCY_BANDS.items()},
                **row,
            )
        )
    KpiItem.objects.bulk_create(items)
    refresh_totals(sheet)

    result.sheet_ids.append(sheet.pk)
    result.messages.append(
        f"{employee.name} {year}: {len(parsed['kpi'])} KPI and "
        f"{len(parsed['value'])} core value rows imported from sheet '{ws.title}'."
    )


@transaction.atomic
def import_workbook(
    uploaded_file: BinaryIO,
    *,
    overwrite: bool = False,
    employee: Optional[Employee] = None,
) -> ImportResult:
    """Import every appraisal sheet; with ``employee`` the workbook must hold exactly one."""
    result = ImportResult()
    raw = uploaded_file.read()
    filename = getattr(uploaded_file, "name", "") or "appraisal.xlsx"
    try:
        wb = load_workbook(BytesIO(raw), data_only=False)
    except Exception as exc:  # openpyxl raises many types for bad files
        result.errors.append(f"Cannot read the Excel file: {exc}")
        return result

    sheets = [ws for ws in wb.worksheets if is_appraisal_sheet(ws)]
    if not sheets:
        result.errors.append("No Performance Appraisal sheet found (title PERFORMANCE APPRAISAL in B2).")
        return result
    if employee is not None and len(sheets) > 1:
        result.errors.append(
            f"The file has {len(sheets)} appraisal sheets. Leave the employee empty to "
            "match every sheet by NAME."
        )
        return result

    lookup = _Lookup()
    for ws in sheets:
        _import_worksheet(
            ws,
            file_bytes=raw,
            filename=filename,
            overwrite=overwrite,
            result=result,
            employee=employee,
            lookup=lookup,
        )
    return result
