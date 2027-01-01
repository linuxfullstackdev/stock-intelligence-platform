"""What is known about the scale of a stored series, and the series adjusted with it (C4)."""

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sip_platform.core.exceptions import DomainError
from sip_platform.domains.market_data.adjustments import (
    FORMULA_VERSION,
    SETTLED,
    CheckState,
    DayPrices,
    Jump,
    adjust_price,
    adjust_volume,
    factor_for_day,
    find_jumps,
)
from sip_platform.domains.market_data.contracts import (
    AdjustmentCheckContract,
    BarQuery,
    CorporateActionKind,
    MarketBarContract,
    PriceSeriesContract,
    RunStatus,
)
from sip_platform.domains.market_data.history import as_utc
from sip_platform.domains.market_data.models import (
    CorporateActionCheckModel,
    CorporateActionModel,
    CorporateActionReadModel,
    HistoryRefreshModel,
    PriceMoveAnswerModel,
)
from sip_platform.domains.market_data.prices import read_bars, require_viewer
from sip_platform.domains.market_data.providers import CORPORATE_ACTION_SOURCE
from sip_platform.shared_finance.timezones import to_ist

# Upstox's records reached back 349 days or more when read on 2026-12-29. Its depth is not
# published, so a little less is claimed.
RECORDS_REACH_BACK = timedelta(days=330)
_ANSWER_STILL_FITS = Fraction(5, 100)


class Check(NamedTuple):
    """Newest decision for one ex-date. `factor` is None when the record was unusable."""

    state: CheckState
    method: str
    factor: Fraction | None
    checked_at: datetime


class Scale(NamedTuple):
    """Comparable with ==, so a reader notices a change made while it was reading."""

    refresh_open: bool
    refresh_id: UUID | None
    left_out_day: date | None
    events: dict[date, Fraction | None]
    checks: dict[date, Check]
    answers: dict[date, Decimal]
    records_from: date | None

    def state(self, ex_date: date) -> CheckState:
        """A decision about another factor does not count."""
        check = self.checks.get(ex_date)
        if check is None or check.factor != self.events[ex_date]:
            return CheckState.PENDING
        return check.state

    def applied(self) -> dict[date, Fraction]:
        """Only what the provider missed is adjusted here."""
        return {
            ex_date: factor
            for ex_date, factor in self.events.items()
            if factor is not None and self.state(ex_date) is CheckState.NOT_ADJUSTED
        }

    def unsettled(self) -> list[date]:
        return [ex_date for ex_date in self.events if self.state(ex_date) not in SETTLED]


def to_fraction(numerator: int | None, denominator: int | None) -> Fraction | None:
    return None if numerator is None or denominator is None else Fraction(numerator, denominator)


def load_events(session: Session, instrument_id: UUID, today: date) -> dict[date, Fraction | None]:
    """Combined factor of each past ex-date, or None if any record for it is unusable.

    The owner's record replaces the provider's for the same kind and date.
    """
    found: dict[tuple[date, str], dict[bool, set[Fraction | None]]] = {}
    rows = session.execute(
        select(
            CorporateActionModel.ex_date,
            CorporateActionModel.kind,
            CorporateActionModel.owner_user_id,
            CorporateActionModel.factor_numerator,
            CorporateActionModel.factor_denominator,
        ).where(
            CorporateActionModel.instrument_id == instrument_id,
            CorporateActionModel.withdrawn_at_utc.is_(None),
            CorporateActionModel.ex_date <= today,
            CorporateActionModel.kind.in_(
                (CorporateActionKind.SPLIT.value, CorporateActionKind.BONUS.value)
            ),
        )
    )
    for ex_date, kind, owner, numerator, denominator in rows:
        by_origin = found.setdefault((ex_date, kind), {})
        by_origin.setdefault(owner is not None, set()).add(to_fraction(numerator, denominator))
    events: dict[date, Fraction | None] = {}
    for (ex_date, _), by_origin in found.items():
        factors = by_origin.get(True) or by_origin[False]
        # Two different ratios for one event cannot both be right.
        factor = next(iter(factors)) if len(factors) == 1 else None
        known = events.get(ex_date, Fraction(1))
        events[ex_date] = None if factor is None or known is None else known * factor
    return events


def load_checks(session: Session, instrument_id: UUID, source_id: str) -> dict[date, Check]:
    rows = session.execute(
        select(
            CorporateActionCheckModel.ex_date,
            CorporateActionCheckModel.state,
            CorporateActionCheckModel.method,
            CorporateActionCheckModel.factor_numerator,
            CorporateActionCheckModel.factor_denominator,
            CorporateActionCheckModel.checked_at_utc,
        )
        .where(
            CorporateActionCheckModel.instrument_id == instrument_id,
            CorporateActionCheckModel.source_id == source_id,
        )
        .order_by(CorporateActionCheckModel.check_id)
    )
    return {
        ex_date: Check(CheckState(state), method, to_fraction(top, bottom), as_utc(checked))
        for ex_date, state, method, top, bottom, checked in rows
    }


def load_scale(session: Session, instrument_id: UUID, source_id: str, current: datetime) -> Scale:
    # Plain columns, not objects: a session would hand back its own older copy of an object.
    refresh = session.execute(
        select(
            HistoryRefreshModel.refresh_id,
            HistoryRefreshModel.finished_at_utc,
            HistoryRefreshModel.left_out_day,
        )
        .where(
            HistoryRefreshModel.source_id == source_id,
            HistoryRefreshModel.instrument_id == instrument_id,
        )
        .order_by(HistoryRefreshModel.requested_at_utc.desc(), HistoryRefreshModel.refresh_id)
        .limit(1)
    ).first()
    answers: dict[date, Decimal] = {}
    for day, ratio, is_real in session.execute(
        select(PriceMoveAnswerModel.day, PriceMoveAnswerModel.ratio, PriceMoveAnswerModel.is_real)
        .where(PriceMoveAnswerModel.instrument_id == instrument_id)
        .order_by(PriceMoveAnswerModel.answer_id)
    ):
        answers.pop(day, None)
        if is_real:
            answers[day] = ratio
    first_read = session.scalar(
        select(func.min(CorporateActionReadModel.read_at_utc)).where(
            CorporateActionReadModel.instrument_id == instrument_id,
            CorporateActionReadModel.status == RunStatus.SUCCEEDED.value,
        )
    )
    return Scale(
        refresh_open=refresh is not None and refresh.finished_at_utc is None,
        refresh_id=refresh.refresh_id if refresh is not None else None,
        left_out_day=refresh.left_out_day if refresh is not None else None,
        events=load_events(session, instrument_id, to_ist(current).date()),
        checks=load_checks(session, instrument_id, source_id),
        answers=answers,
        records_from=to_ist(as_utc(first_read)).date() - RECORDS_REACH_BACK if first_read else None,
    )


def open_jumps(
    days: Sequence[DayPrices], applied: Mapping[date, Fraction], answers: Mapping[date, Decimal]
) -> tuple[Jump, ...]:
    """Jumps left in the adjusted series, without those the owner called real.

    Looking at the result, not at the stored prices, also catches a double adjustment.
    """
    scaled = [
        DayPrices(item.day, adjust_price(item.open, factor), adjust_price(item.close, factor))
        for item in days
        for factor in (factor_for_day(applied, item.day),)
    ]
    found = []
    for jump in find_jumps(scaled):
        answer = answers.get(jump.day)
        # An answer was about one size of jump. Another size on that day is a new question.
        if answer is None or abs(jump.ratio - Fraction(answer)) > _ANSWER_STILL_FITS * jump.ratio:
            found.append(jump)
    return tuple(found)


def to_days(bars: Iterable[MarketBarContract]) -> list[DayPrices]:
    """First open and last close per India day, from bars in time order."""
    days: list[DayPrices] = []
    for bar in bars:
        day = to_ist(bar.bar_timestamp).date()
        if days and days[-1].day == day:
            days[-1] = days[-1]._replace(close=bar.close)
        else:
            days.append(DayPrices(day, bar.open, bar.close))
    return days


def read_series(
    session: Session,
    query: BarQuery,
    *,
    source_id: str,
    viewer_user_id: UUID,
    current: datetime | None = None,
) -> PriceSeriesContract:
    """Return prices on one scale, and from which day they can be compared."""
    moment = current or datetime.now(tz=UTC)
    require_viewer(session, source_id, viewer_user_id)
    try:
        require_viewer(session, CORPORATE_ACTION_SOURCE, viewer_user_id)
        records_allowed = True
    except DomainError:
        records_allowed = False  # Without the records nothing can be said about the scale.
    before = load_scale(session, query.instrument_id, source_id, moment)
    bars = read_bars(session, query, source_id=source_id, viewer_user_id=viewer_user_id)
    scale = load_scale(session, query.instrument_id, source_id, moment)
    if not records_allowed or not bars or scale.refresh_open or before != scale:
        return _series(bars, None, (), scale if records_allowed else None, {})

    applied = scale.applied()
    days = to_days(bars)
    breaks = {jump.day for jump in open_jumps(days, applied, scale.answers)}
    breaks.update(ex_date for ex_date in scale.unsettled() if ex_date > days[0].day)
    left_out = scale.left_out_day
    if left_out is not None and left_out >= days[0].day:
        breaks.add(left_out + timedelta(days=1))
    newest = max(breaks, default=days[0].day)
    return _series(
        bars, newest if newest <= days[-1].day else None, tuple(sorted(breaks)), scale, applied
    )


def _series(
    bars: tuple[MarketBarContract, ...],
    comparable_from: date | None,
    breaks: tuple[date, ...],
    scale: Scale | None,
    applied: Mapping[date, Fraction],
) -> PriceSeriesContract:
    records_from = scale.records_from if scale is not None else None
    settled = comparable_from is not None and not breaks and records_from is not None
    basis = "SPLIT_BONUS_ADJUSTED" if settled else "UNCONFIRMED"
    used = []
    if scale is not None and bars:
        first_day = to_ist(bars[0].bar_timestamp).date()
        used = [
            AdjustmentCheckContract(
                source_id=bars[0].provenance.source_id,
                ex_date=ex_date,
                price_factor=str(factor),
                state=scale.checks[ex_date].state,
                method=scale.checks[ex_date].method,
                formula_version=FORMULA_VERSION,
                checked_at=scale.checks[ex_date].checked_at,
            )
            for ex_date, factor in sorted(applied.items())
            if ex_date > first_day
        ]
    return PriceSeriesContract.model_validate(
        {
            "bars": tuple(_adjust(bar, applied, basis) for bar in bars),
            "adjustment_basis": basis,
            "comparable_from": comparable_from,
            "breaks": breaks,
            "records_from": records_from,
            "applied_events": tuple(used),
            "formula_version": FORMULA_VERSION,
        }
    )


def _adjust(
    bar: MarketBarContract, applied: Mapping[date, Fraction], basis: str
) -> MarketBarContract:
    factor = factor_for_day(applied, to_ist(bar.bar_timestamp).date())
    return bar.model_copy(
        update={
            "open": adjust_price(bar.open, factor),
            "high": adjust_price(bar.high, factor),
            "low": adjust_price(bar.low, factor),
            "close": adjust_price(bar.close, factor),
            "volume": adjust_volume(bar.volume, factor),
            "provenance": bar.provenance.model_copy(update={"adjustment_basis": basis}),
        }
    )
