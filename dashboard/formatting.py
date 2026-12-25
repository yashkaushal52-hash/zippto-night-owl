"""Consistent number formatting for the dashboard (display only, no calculations)."""

from __future__ import annotations

MINUS = "\u2212"


def _sign(value: float, signed: bool) -> str:
    if value < 0:
        return MINUS
    return "+" if signed and value > 0 else ""


def _indian_group(whole: str) -> str:
    """Group digits the Indian way: 1234567 -> 12,34,567."""
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([*parts, tail])


def inr(value: float, decimals: int = 2, signed: bool = False) -> str:
    """Format rupees with the sign before the symbol, e.g. -21.52 -> −₹21.52."""
    if value != value:  # NaN
        return "–"
    value = round(float(value), decimals)
    whole, _, frac = f"{abs(value):.{decimals}f}".partition(".")
    return f"{_sign(value, signed)}₹{_indian_group(whole)}{'.' + frac if frac else ''}"


def inr_short(value: float, signed: bool = False) -> str:
    """Format large rupee amounts in lakh or crore."""
    size = abs(value)
    if size >= 1e7:
        return f"{_sign(value, signed)}₹{size / 1e7:.2f} crore"
    if size >= 1e5:
        return f"{_sign(value, signed)}₹{size / 1e5:.2f} lakh"
    return inr(value, 0, signed)


def num(value: float, decimals: int = 2, signed: bool = False) -> str:
    """Format a plain number with thousands separators and a true minus sign."""
    if value != value:
        return "–"
    value = round(float(value), decimals)
    return f"{_sign(value, signed)}{abs(value):,.{decimals}f}"


def p_value(p: float) -> str:
    return "<0.0001" if p < 0.0001 else f"{p:.4f}"
