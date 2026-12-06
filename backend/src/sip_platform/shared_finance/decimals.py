"""Decimal-safe arithmetic and explicit null-preserving helpers (REQ-016, REQ-060)."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from sip_platform.core.exceptions import ValidationError
from sip_platform.shared_finance.provenance import MissingReason

DecimalInput = Decimal | int | str


def to_decimal(value: DecimalInput) -> Decimal:
    """Convert numeric values to finite Decimal, rejecting binary floats to prevent rounding drift."""
    if isinstance(value, bool):
        raise ValidationError("Boolean values cannot be converted to financial Decimal.")
    if isinstance(value, float):
        raise ValidationError("Binary float inputs are forbidden for financial values; pass Decimal, int, or str.")
    if isinstance(value, str) and not value.strip():
        raise ValidationError("Empty string cannot be converted to financial Decimal.")

    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(f"Invalid decimal numeric input: {value!r}") from exc

    if not dec.is_finite():
        raise ValidationError(f"Non-finite decimal value is not allowed: {value!r}")
    return dec


def round_decimal(value: Decimal, places: int = 2) -> Decimal:
    """Round a finite Decimal using explicit ROUND_HALF_UP financial convention."""
    if places < 0:
        raise ValidationError("Decimal rounding places must be non-negative.")
    dec = to_decimal(value)
    quantum = Decimal(10) ** (-places)
    return dec.quantize(quantum, rounding=ROUND_HALF_UP)


def safe_divide(
    numerator: Decimal | None,
    denominator: Decimal | None,
    *,
    places: int = 4,
) -> tuple[Decimal | None, MissingReason | None]:
    """Divide numerator by denominator while preserving missing/zero inputs (never coerce None -> 0)."""
    if numerator is None or denominator is None:
        return None, MissingReason.NOT_REPORTED

    num_dec = to_decimal(numerator)
    den_dec = to_decimal(denominator)
    if den_dec == Decimal("0"):
        return None, MissingReason.ZERO_DENOMINATOR

    return round_decimal(num_dec / den_dec, places=places), None
