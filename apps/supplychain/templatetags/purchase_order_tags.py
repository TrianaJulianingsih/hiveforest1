from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()


@register.filter(name="format_num")
def format_num(value, decimals=2):
    """
    Format number with thousands separator comma and fixed decimal places.
    Example: 153216 -> 153,216.00
    """
    if value is None or value == "":
        return "-"
    try:
        d = Decimal(str(value))
        fmt = f"{{:,.{decimals}f}}"
        return fmt.format(d)
    except (InvalidOperation, ValueError, TypeError):
        return value


@register.filter(name="format_coo")
def format_coo(value):
    """
    Format COO number to preserve leading zeros and avoid '1.0' float formatting.
    """
    if not value or str(value).strip().lower() in ["", "none", "nan", "-"]:
        return "-"
    s = str(value).strip()
    if s.endswith(".0"):
        s = s[:-2]
    if s.isdigit() and len(s) < 3:
        s = s.zfill(3)
    return s


@register.filter(name="format_qty")
def format_qty(value):
    """
    Format quantity nicely without unnecessary trailing zeros if whole.
    """
    if value is None or value == "":
        return "-"
    try:
        d = Decimal(str(value))
        if d == d.to_integral():
            return f"{int(d):,}"
        return f"{d:,.2f}"
    except Exception:
        return value
