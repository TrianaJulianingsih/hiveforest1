"""Export a KpiSheet in the layout of the HR Performance Appraisal template."""

from __future__ import annotations

from io import BytesIO
from itertools import groupby

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.humancapital.services.performance_scoring_services import DISCIPLINARY_CHOICES, RATINGS, RATING_BELOW, summarize
from apps.humancapital.services.performance_sheets_services import sheet_items

BLUE = PatternFill("solid", fgColor="2F5597")
LIGHT = PatternFill("solid", fgColor="4472C4")
HEAD = PatternFill("solid", fgColor="D9E2F3")
BAND_FILLS = {5: "5B9BD5", 4: "9DC3E6", 3: "70AD47", 2: "FFC000", 1: "FF5050"}
THIN = Side(style="thin", color="ADB5BD")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(wrap_text=True, horizontal="center", vertical="center")
WHITE_BOLD = Font(bold=True, color="FFFFFF")
WIDTHS = {"A": 2, "B": 6, "C": 34, "D": 2, "E": 9, "F": 40, "G": 12, "H": 9,
          "I": 14, "J": 14, "K": 14, "L": 14, "M": 14, "N": 12, "O": 9, "P": 30}


def _num(value, places=2):
    return None if value is None else round(float(value), places)


def build_workbook(sheet) -> bytes:
    items = sheet_items(sheet)
    summary = summarize(sheet, items)
    header = sheet.header or {}

    wb = Workbook()
    ws = wb.active
    ws.title = (sheet.employee.name or "KPI")[:31]
    for col, width in WIDTHS.items():
        ws.column_dimensions[col].width = width

    def put(row, col, value, *, fill=None, font=None, align=WRAP, border=True):
        cell = ws.cell(row, col, value)
        cell.alignment = align
        if fill:
            cell.fill = fill
        if font:
            cell.font = font
        if border:
            cell.border = BOX
        return cell

    def band_row(row, fill, font, cols=range(2, 17)):
        for col in cols:
            put(row, col, ws.cell(row, col).value, fill=fill, font=font)

    ws.merge_cells("B2:P2")
    put(2, 2, f"PERFORMANCE APPRAISAL {sheet.year}", font=Font(bold=True, size=14), align=CENTER, border=False)
    ws.merge_cells("B3:P3")
    put(3, 2, header.get("company", ""), font=Font(bold=True), align=CENTER, border=False)
    meta = (
        (4, "NAME:", sheet.employee.name, "JABATAN:", header.get("position", "")),
        (5, "LOCATION:", header.get("location", ""), "LEVEL:", header.get("level", "")),
        (6, "DEPARTMENT:", header.get("department", ""), "PERIOD:", sheet.year),
    )
    for row, l1, v1, l2, v2 in meta:
        put(row, 2, l1, font=Font(bold=True), border=False)
        put(row, 3, v1, border=False)
        put(row, 9, l2, font=Font(bold=True), border=False)
        put(row, 10, v2, border=False)

    heads = {2: "No", 3: "Strategic Objective", 5: "KPI ID", 6: "Key Performance Indicator",
             7: "UoM", 8: "Weight (%)", 9: "Target", 14: "Achievement", 15: "Final Score", 16: "Keterangan"}
    for col in range(2, 17):
        put(8, col, heads.get(col, ""), fill=HEAD, font=Font(bold=True), align=CENTER)
        put(9, col, "", fill=HEAD, align=CENTER)
    for n, col in zip((5, 4, 3, 2, 1), range(9, 14)):
        put(9, col, n, fill=PatternFill("solid", fgColor=BAND_FILLS[n]), font=Font(bold=True), align=CENTER)

    row = 10

    def item_row(it, label=""):
        nonlocal row
        put(row, 2, label)
        put(row, 3, it.objective)
        put(row, 4, "")
        put(row, 5, it.code)
        put(row, 6, it.indicator)
        put(row, 7, it.uom, align=CENTER)
        put(row, 8, _num(it.weight), align=CENTER)
        for n, col in zip((5, 4, 3, 2, 1), range(9, 14)):
            put(row, col, getattr(it, f"band_{n}"), align=CENTER)
        put(row, 14, it.score, align=CENTER)
        put(row, 15, _num(it.final_score), align=CENTER)
        put(row, 16, it.notes)
        row += 1

    kpis = [it for it in items if it.item_type == "kpi"]
    for perspective, group in groupby(kpis, key=lambda it: it.perspective):
        group = list(group)
        put(row, 2, (perspective.name if perspective else "OTHER").upper())
        put(row, 8, _num(sum(it.weight or 0 for it in group)), align=CENTER)
        put(row, 15, _num(sum(it.final_score or 0 for it in group)), align=CENTER)
        band_row(row, LIGHT, WHITE_BOLD)
        row += 1
        last_objective = None
        for it in group:
            show = it.objective != last_objective
            item_row(it, (perspective.code if perspective else "") if show else "")
            if not show:
                ws.cell(row - 1, 3).value = ""
            last_objective = it.objective

    put(row, 2, f"INDIVIDUAL PERFORMANCE ({sheet.kpi_pct:g}%)")
    put(row, 8, _num(summary["kpi_weight_total"]), align=CENTER)
    put(row, 12, "Subtotal [ A ]")
    put(row, 15, _num(summary["subtotal_kpi"]), align=CENTER)
    band_row(row, BLUE, WHITE_BOLD)
    row += 1

    for it in (it for it in items if it.item_type == "value"):
        item_row(it, it.indicator)
        ws.cell(row - 1, 6).value = ""
    put(row, 2, f"SPICA CORE VALUE ({sheet.value_pct:g}%)")
    put(row, 8, _num(summary["value_weight_total"]), align=CENTER)
    put(row, 12, "Subtotal [ B ]")
    put(row, 15, _num(summary["subtotal_value"]), align=CENTER)
    band_row(row, BLUE, WHITE_BOLD)
    row += 2

    put(row, 2, f"Total KPI x Weighted ({sheet.kpi_pct:g}%)", border=False)
    put(row, 8, _num((summary["subtotal_kpi"] or 0) * sheet.kpi_pct / 100), border=False)
    put(row, 14, "Total Score", font=Font(bold=True), border=False)
    put(row, 15, _num(summary["total"]), font=Font(bold=True), border=False)
    row += 1
    put(row, 2, f"Total SPICA x Weighted ({sheet.value_pct:g}%)", border=False)
    put(row, 8, _num((summary["subtotal_value"] or 0) * sheet.value_pct / 100), border=False)
    row += 1

    put(row, 2, "DISCIPLINARY")
    for score, col in zip((0, 3, 4, 5), (9, 11, 12, 13)):
        put(row, col, score, align=CENTER)
    band_row(row, LIGHT, WHITE_BOLD)
    row += 1
    labels = dict(DISCIPLINARY_CHOICES)
    put(row, 2, "PD.1")
    put(row, 3, "Personnel Disciplinary")
    put(row, 6, "Based on ST/SP")
    put(row, 7, "Actual", align=CENTER)
    put(row, 8, _num(sheet.disciplinary_weight_pct), align=CENTER)
    for score, col in zip((0, 3, 4, 5), (9, 11, 12, 13)):
        put(row, col, labels[score], align=CENTER)
    put(row, 14, labels.get(sheet.disciplinary_score, ""), align=CENTER)
    put(row, 15, _num(summary["penalty"]), align=CENTER)
    row += 2

    put(row, 2, "Saran Pengembangan:", font=Font(bold=True), border=False)
    put(row, 14, "Score", border=False)
    put(row, 15, _num(summary["total"]), border=False)
    row += 1
    ws.merge_cells(start_row=row, start_column=2, end_row=row + 5, end_column=7)
    put(row, 2, sheet.development_notes)
    put(row, 14, "ST/SP", border=False)
    put(row, 15, _num(summary["penalty"]), border=False)
    put(row + 1, 14, "Final Score", font=Font(bold=True), border=False)
    put(row + 1, 15, _num(summary["final_score"]), font=Font(bold=True), border=False)
    put(row + 1, 16, summary["rating"], font=Font(bold=True), border=False)

    put(row, 9, "Rentang Nilai", font=Font(bold=True), border=False)
    for k, (bound, label, _css) in enumerate(RATINGS, start=1):
        put(row + k, 9, f"{'>' if k == 1 else '≥'} {bound}", border=False)
        put(row + k, 11, label.title(), border=False)
    put(row + len(RATINGS) + 1, 9, f"< {RATINGS[-1][0]}", border=False)
    put(row + len(RATINGS) + 1, 11, RATING_BELOW[0].title(), border=False)

    ws.freeze_panes = "B10"
    ws.sheet_view.zoomScale = 85
    ws.print_options.horizontalCentered = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.print_area = f"B2:{get_column_letter(16)}{row + 7}"

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
