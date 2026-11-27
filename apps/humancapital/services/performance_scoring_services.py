# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Scoring Services                          ║
# ║  Type: Service                                              ║
# ║  Purpose: Scoring rules & rating calculation for KPI sheets ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/services/performance_scoring_services.py ║
# ║  Created: 2026-10-15 by Antigravity                        ║
# ║  Updates: Consolidated into humancapital module             ║
# ╚════════════════════════════════════════════════════════════╝
"""Scoring rules of the Performance Appraisal (same as the Excel template).

- Each KPI / core value row gets an achievement score 1..5 against its target bands.
- Row final = score * weight%; weights inside the KPI block and the core value block
  each sum to 100%, so both subtotals are on the 1..5 scale.
- Total = KPI subtotal * KPI% + core value subtotal * core value%.
- Disciplinary (ST/SP) is a penalty: score 0 / 3 / 4 / 5 (none / SP1 / SP2 / SP3) * weight%.
- Final score = total - penalty, mapped to a rating ("Rentang Nilai").
"""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Optional

Q4 = Decimal("0.0001")
SCORES = (5, 4, 3, 2, 1)

DISCIPLINARY_CHOICES = (
    (0, "None"),
    (3, "SP1"),
    (4, "SP2"),
    (5, "SP3"),
)

# Same 5 proficiency bands for every core value and level.
PROFICIENCY_BANDS = {
    5: "Culture Enabler / Transformative",
    4: "Role Model / Pro Active",
    3: "Capable / Consistent",
    2: "Developing / Inconsistent",
    1: "Not Observable",
}
PROFICIENCY_UOM = "Level of Proficiency"

# (lower bound, label, css); the first bound is exclusive (> 4), the others inclusive.
RATINGS = (
    (Decimal("4"), "SPECIAL (A)", "a"),
    (Decimal("3.7"), "ABOVE EXPECTATION (B+)", "bplus"),
    (Decimal("3"), "MEET EXPECTATION (B)", "b"),
    (Decimal("2.7"), "ALMOST MEET EXPECTATION (C)", "c"),
)
RATING_BELOW = ("BELOW EXPECTATION (D-)", "d")
RATING_CSS = {label: css for _bound, label, css in RATINGS} | {RATING_BELOW[0]: RATING_BELOW[1]}


def rating_for(score: Optional[Decimal]) -> tuple[str, str]:
    if score is None:
        return "", ""
    if score > RATINGS[0][0]:
        return RATINGS[0][1], RATINGS[0][2]
    for bound, label, css in RATINGS[1:]:
        if score >= bound:
            return label, css
    return RATING_BELOW


def _sum(values: Iterable[Optional[Decimal]]) -> Optional[Decimal]:
    vals = [v for v in values if v is not None]
    return sum(vals, Decimal("0")) if vals else None


def weight_total(items) -> Decimal:
    return sum((it.weight or Decimal("0") for it in items), Decimal("0"))


def summarize(sheet, items) -> dict:
    """Subtotals, weighted total, penalty and rating for a sheet."""
    kpi_items = [it for it in items if it.item_type == "kpi"]
    value_items = [it for it in items if it.item_type == "value"]

    subtotal_kpi = _sum(it.final_score for it in kpi_items)
    subtotal_value = _sum(it.final_score for it in value_items)
    penalty = (
        Decimal(sheet.disciplinary_score or 0) * (sheet.disciplinary_weight_pct or 0) / 100
    ).quantize(Q4)

    total = None
    if subtotal_kpi is not None or subtotal_value is not None:
        total = (
            (subtotal_kpi or 0) * sheet.kpi_pct / 100
            + (subtotal_value or 0) * sheet.value_pct / 100
        ).quantize(Q4)
    final = (total - penalty).quantize(Q4) if total is not None else None
    rating, rating_css = rating_for(final)

    scorable = kpi_items + value_items
    filled = sum(1 for it in scorable if it.score is not None)
    return {
        "kpi_pct": sheet.kpi_pct,
        "value_pct": sheet.value_pct,
        "subtotal_kpi": subtotal_kpi,
        "subtotal_value": subtotal_value,
        "kpi_weight_total": weight_total(kpi_items),
        "value_weight_total": weight_total(value_items),
        "total": total,
        "penalty": penalty,
        "final_score": final,
        "rating": rating,
        "rating_css": rating_css,
        "filled_count": filled,
        "scorable_count": len(scorable),
        "is_complete": bool(scorable) and filled == len(scorable),
    }
