"""Shared Indian-numbering formatters for the AQUASTAR Sales Intelligence Platform.

Formatting is presentation-only. Keep calculations and stored values numeric.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def _to_decimal(value: object) -> Decimal | None:
    """Convert a numeric value to Decimal without accepting complex values."""
    if value is None:
        return None

    if isinstance(value, bool):
        return Decimal(int(value))

    if isinstance(value, Decimal):
        return value if value.is_finite() else None

    if isinstance(value, (int, float, str)):
        try:
            result = Decimal(str(value).strip())
        except (InvalidOperation, ValueError):
            return None
        return result if result.is_finite() else None

    return None


def _indian_grouping(value: int) -> str:
    """Format an integer with Indian comma grouping: 12,34,56,789."""
    digits = str(abs(value))
    if len(digits) <= 3:
        grouped = digits
    else:
        last_three = digits[-3:]
        remaining = digits[:-3]
        groups: list[str] = []
        while remaining:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        grouped = ",".join(reversed(groups)) + "," + last_three

    return f"-{grouped}" if value < 0 else grouped


def format_inr(
    value: object,
    decimals: int = 2,
    compact: bool = True,
    symbol: str = "₹",
) -> str:
    """Format a value in INR using Indian units (L and Cr).

    Examples:
        125000 -> ₹1.25 L
        960707203.89 -> ₹96.07 Cr
        12500 -> ₹12,500.00
    """
    number = _to_decimal(value)
    if number is None:
        return "—"

    precision = max(0, min(decimals, 6))
    quantum = Decimal("1").scaleb(-precision)
    absolute = abs(number)

    if compact and absolute >= Decimal("10000000"):
        scaled = number / Decimal("10000000")
        suffix = "Cr"
    elif compact and absolute >= Decimal("100000"):
        scaled = number / Decimal("100000")
        suffix = "L"
    else:
        scaled = number
        suffix = ""

    rounded = scaled.quantize(quantum, rounding=ROUND_HALF_UP)
    if not suffix and rounded == rounded.to_integral_value():
        number_text = _indian_grouping(int(rounded))
    elif not suffix:
        whole = int(abs(rounded))
        fraction = f"{abs(rounded) - Decimal(whole):.{precision}f}".split(".")[-1]
        sign = "-" if rounded < 0 else ""
        number_text = f"{sign}{_indian_grouping(whole)}.{fraction}"
    else:
        number_text = f"{rounded:,.{precision}f}"

    suffix_text = f" {suffix}" if suffix else ""
    sign = "-" if number_text.startswith("-") else ""
    unsigned_text = number_text[1:] if sign else number_text
    return f"{sign}{symbol}{unsigned_text}{suffix_text}"


def format_indian_number(value: object, decimals: int = 0) -> str:
    """Format a non-currency number with Indian comma grouping."""
    number = _to_decimal(value)
    if number is None:
        return "—"

    precision = max(0, min(decimals, 6))
    rounded = number.quantize(
        Decimal("1").scaleb(-precision),
        rounding=ROUND_HALF_UP,
    )
    whole = int(abs(rounded))
    sign = "-" if rounded < 0 else ""
    grouped = _indian_grouping(whole)

    if precision == 0:
        return f"{sign}{grouped}"

    fraction = f"{abs(rounded) - Decimal(whole):.{precision}f}".split(".")[-1]
    return f"{sign}{grouped}.{fraction}"


def format_inr_axis(value: object) -> str:
    """Compact INR label suitable for Plotly axis ticks."""
    return format_inr(value, decimals=1, compact=True)
