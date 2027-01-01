"""Split and bonus formulas, version `split-bonus-1` (SIP-24 / C4). Pure functions only.

The owner approved them on 2027-01-01; `docs/tasks/corporate-actions.md` has the worked examples.
A factor is an exact fraction, so 1/3 is never rounded before the final division.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from fractions import Fraction
from typing import Any, NamedTuple

from sip_platform.core.exceptions import ValidationError

FORMULA_VERSION = "split-bonus-1"
_RATIO = re.compile(r"(\d{1,9}(?:\.\d{1,6})?):(\d{1,9}(?:\.\d{1,6})?)")
UNADJUSTED = Fraction(1)
_NEAR_ONE = Fraction(5, 100)  # A factor this close to 1 cannot be told apart from no change.
_SAME = Fraction(2, 100)
_UNIFORM = Fraction(1, 100)
_NEAREST_AT_MOST = Fraction(120, 100)
_CLEARER_BY = Fraction(110, 100)
_LOWEST_OPEN = Fraction(80, 100)
_HIGHEST_OPEN = Fraction(125, 100)
MIN_DAYS = 3
TEST_A_DAYS = 5
TEST_B_DAYS = 10


class CheckState(StrEnum):
    """Whether the provider already adjusted its prices for an event."""

    PENDING = "PENDING"
    ADJUSTED = "ADJUSTED"
    NOT_ADJUSTED = "NOT_ADJUSTED"
    UNCLEAR = "UNCLEAR"
    NO_BARS = "NO_BARS"


SETTLED = frozenset({CheckState.ADJUSTED, CheckState.NOT_ADJUSTED})


def split_factor(new_face_value: Decimal, old_face_value: Decimal) -> Fraction:
    """Formula 1. Face value 10 to 2 gives 1/5; a consolidation gives more than 1."""
    return _positive(new_face_value) / _positive(old_face_value)


def bonus_factor(new_shares: Decimal, held_shares: Decimal) -> Fraction:
    """Formula 2. A bonus of 2:1 gives two new shares for each one held, so 1/3."""
    new, held = _positive(new_shares), _positive(held_shares)
    return held / (new + held)


def parse_ratio(value: Any) -> tuple[Decimal, Decimal]:
    """Read `2:1`. Raise ValidationError for anything else."""
    match = _RATIO.fullmatch(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise ValidationError("A ratio is written as two numbers with a colon, such as 2:1.")
    first, second = Decimal(match[1]), Decimal(match[2])
    if first == 0 or second == 0:
        raise ValidationError("A ratio needs two numbers above zero.")
    return first, second


def _positive(value: Decimal) -> Fraction:
    if not value.is_finite() or value <= 0:
        raise ValidationError("A ratio needs two numbers above zero.")
    return Fraction(value)


def factor_for_day(factors: Mapping[date, Fraction], day: date) -> Fraction:
    """Formula 3 and the rule for 4 and 5: multiply the events whose ex-date is after the day."""
    product = UNADJUSTED
    for ex_date, factor in factors.items():
        if ex_date > day:
            product *= factor
    return product


def adjust_price(price: Decimal, factor: Fraction) -> Decimal:
    """Formula 4. Not rounded: only the final division can be inexact, in its 28th digit."""
    if factor == UNADJUSTED:
        return price
    return price * factor.numerator / factor.denominator


def adjust_volume(volume: int, factor: Fraction) -> int:
    """Formula 5, in whole shares."""
    if factor == UNADJUSTED:
        return volume
    shares = Decimal(volume) * factor.denominator / factor.numerator
    return int(shares.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _within(value: Fraction, target: Fraction, tolerance: Fraction) -> bool:
    return abs(value - target) <= tolerance * target


def _median(values: Iterable[Fraction]) -> Fraction:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def too_small_to_tell(factor: Fraction) -> bool:
    return _within(factor, UNADJUSTED, _NEAR_ONE)


def check_by_rewrite(
    closes: Sequence[tuple[Decimal, Decimal]], factor: Fraction
) -> CheckState | None:
    """Compare (old, new) closes of days first stored before the ex-date.

    This is test A. None means it cannot decide, so test B is used.
    """
    if too_small_to_tell(factor):
        return CheckState.UNCLEAR
    if any(old <= 0 or new <= 0 for old, new in closes):
        return CheckState.UNCLEAR
    if len(closes) < MIN_DAYS:
        return None
    change = _median(Fraction(new) / Fraction(old) for old, new in closes)
    if _within(change, factor, _SAME):
        return CheckState.ADJUSTED
    if _within(change, UNADJUSTED, _SAME):
        return CheckState.NOT_ADJUSTED
    return None


def check_by_gap(
    close_before: Decimal | None, open_after: Decimal | None, factor: Fraction
) -> CheckState:
    """Test B: compare the first open on or after the ex-date with the last close before it."""
    if too_small_to_tell(factor):
        return CheckState.UNCLEAR
    if close_before is None or open_after is None:
        return CheckState.NO_BARS
    if close_before <= 0 or open_after <= 0:
        return CheckState.UNCLEAR
    ratio = Fraction(open_after) / Fraction(close_before)
    from_adjusted = max(ratio, 1 / ratio)
    from_unadjusted = max(ratio / factor, factor / ratio)
    nearer, farther = sorted((from_adjusted, from_unadjusted))
    if nearer > _NEAREST_AT_MOST or farther < _CLEARER_BY * nearer:
        return CheckState.UNCLEAR
    return CheckState.ADJUSTED if from_adjusted < from_unadjusted else CheckState.NOT_ADJUSTED


class DayPrices(NamedTuple):
    """First open and last close of one India trading day."""

    day: date
    open: Decimal
    close: Decimal


class Jump(NamedTuple):
    """An open far from the previous close. `day` is the first day after the jump."""

    day: date
    previous_day: date
    ratio: Fraction


def find_jumps(days: Sequence[DayPrices]) -> tuple[Jump, ...]:
    """Opens below 0.80 or above 1.25 times the previous close. Exactly those are allowed."""
    found = []
    for before, after in zip(days, days[1:], strict=False):
        if before.close <= 0:
            continue
        ratio = Fraction(after.open) / Fraction(before.close)
        if not _LOWEST_OPEN <= ratio <= _HIGHEST_OPEN:
            found.append(Jump(after.day, before.day, ratio))
    return tuple(found)


def is_rewritten(
    changes: Mapping[date, tuple[Decimal, Decimal]], factors: Mapping[date, Fraction]
) -> bool:
    """Whether repeated days show that the provider changed the scale of its history.

    `changes` has (old, new) closes of changed days. Either 3 days changed by the same ratio, or
    one day before a known event changed by that event's factor.
    """
    ratios = {
        day: Fraction(new) / Fraction(old)
        for day, (old, new) in changes.items()
        if old > 0 and new > 0 and not _within(Fraction(new) / Fraction(old), UNADJUSTED, _SAME)
    }
    for day, ratio in ratios.items():
        if any(ex > day and _within(ratio, factor, _SAME) for ex, factor in factors.items()):
            return True
    return any(
        sum(_within(other, ratio, _UNIFORM) for other in ratios.values()) >= MIN_DAYS
        for ratio in ratios.values()
    )
