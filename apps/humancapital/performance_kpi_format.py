# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance KPI Format                               ║
# ║  Type: Utility                                             ║
# ║  Purpose: Formatting numbers, metrics, and KPI scores       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/performance_kpi_format.py         ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from decimal import Decimal, InvalidOperation

from apps.humancapital.models.performance_kpi_models import PerformanceDataSource


def resolve_measurement_unit(goal):
    if goal.measurement_unit:
        return goal.measurement_unit
    if goal.data_source_id:
        return goal.data_source.measurement_unit
    return PerformanceDataSource.MeasurementUnit.NUMBER


def _to_decimal(value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _format_indonesian_integer(int_str):
    if int_str.startswith("-"):
        sign, digits = "-", int_str[1:]
    else:
        sign, digits = "", int_str
    if not digits.isdigit():
        return int_str
    parts = []
    while digits:
        parts.insert(0, digits[-3:])
        digits = digits[:-3]
    return sign + ".".join(parts)


def _strip_fraction(frac):
    return frac.rstrip("0") if frac else ""


def format_indonesian_number(value, max_decimals=4):
    """1_000_000.5 → 1.000.000,5"""
    d = _to_decimal(value)
    if d is None:
        return ""
    sign = "-" if d < 0 else ""
    d = abs(d)
    if d == d.to_integral_value():
        return sign + _format_indonesian_integer(str(int(d)))
    text = format(d, "f")
    if "." in text:
        whole, frac = text.split(".", 1)
        frac = _strip_fraction(frac)
        if not frac:
            return sign + _format_indonesian_integer(whole)
        return sign + _format_indonesian_integer(whole) + "," + frac
    return sign + _format_indonesian_integer(text)


def format_metric_value(value, unit):
    d = _to_decimal(value)
    if d is None:
        return "—"

    if unit == PerformanceDataSource.MeasurementUnit.PERCENT:
        if d == d.to_integral_value():
            return f"{int(d)}%"
        text = format(d.normalize(), "f").replace(".", ",").rstrip("0").rstrip(",")
        return f"{text}%"

    number_text = format_indonesian_number(d)
    if unit == PerformanceDataSource.MeasurementUnit.RUPIAH:
        return f"Rp {number_text}"
    return number_text


SCORE_CAP = Decimal("100")


def cap_score(score, unit=None):
    """KPI score is a percentage; maximum is 100%."""
    if score is None:
        return None
    if score > SCORE_CAP:
        return SCORE_CAP
    return score


def format_score_display(score):
    if score is None:
        return "—"
    d = _to_decimal(score)
    if d is None:
        return "—"
    text = format(d.quantize(Decimal("0.01")), "f")
    if "." in text:
        whole, frac = text.split(".", 1)
        return f"{_format_indonesian_integer(whole)},{frac}%"
    return f"{_format_indonesian_integer(text)}%"
