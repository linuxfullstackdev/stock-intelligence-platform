"""Read corporate actions, decide which ones the provider already applied, and take the owner's
answers where the rules cannot decide (SIP-24 / C4)."""

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from uuid import UUID, uuid4

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.config import Settings
from sip_platform.core.exceptions import (
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)
from sip_platform.domains.accounts_ops import AuditEvent, record_audit_event
from sip_platform.domains.market_data.adapters.base import ActionRecord
from sip_platform.domains.market_data.adjustments import (
    FORMULA_VERSION,
    SETTLED,
    TEST_A_DAYS,
    TEST_B_DAYS,
    CheckState,
    DayPrices,
    bonus_factor,
    check_by_gap,
    check_by_rewrite,
    parse_ratio,
    split_factor,
)
from sip_platform.domains.market_data.contracts import (
    AdjustmentCheckContract,
    CorporateActionContract,
    CorporateActionKind,
    CorporateActionsContract,
    OwnerActionRequest,
    OwnerCheckRequest,
    OwnerMoveRequest,
    PriceBreakContract,
    PriceBreakPage,
    RunStatus,
)
from sip_platform.domains.market_data.errors import ProviderBusyError, SourceNotApprovedError
from sip_platform.domains.market_data.history import (
    FEEDS,
    as_utc,
    covered_until,
    has_runs_before,
    ist_midnight,
    lock_scale,
    newest_refresh,
    request_refresh,
    revised_since,
)
from sip_platform.domains.market_data.models import (
    CorporateActionCheckModel,
    CorporateActionModel,
    CorporateActionReadModel,
    HistoryRefreshModel,
    PriceBarEodModel,
    PriceBarIntraday15mModel,
    PriceBreakModel,
    PriceMoveAnswerModel,
)
from sip_platform.domains.market_data.prices import require_viewer
from sip_platform.domains.market_data.providers import (
    CORPORATE_ACTION_SOURCE,
    open_upstox_corporate_actions,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.domains.market_data.scale import load_scale, open_jumps, to_fraction
from sip_platform.shared_finance.timezones import to_ist

_log = logging.getLogger(__name__)
_registry = SourceRegistryService()
READ_EVERY = timedelta(days=7)
READS_PER_JOB = 150  # Leaves most of each job's 20 minutes to the prices.
MAX_FAILURES_IN_A_ROW = 5
# The provider drops records after about a year. A younger one that disappears was taken back.
_STILL_LISTED = timedelta(days=300)
_TEST_A_LOOK_BACK = timedelta(days=30)
Targets = Sequence[tuple[UUID, str]]


def history_start(settings: Settings, timeframe: str, today: date) -> date:
    """First day wanted for a feed."""
    days = (
        settings.price_backfill_days_eod if timeframe == "1d" else settings.price_backfill_days_15m
    )
    return today - timedelta(days=days)


# --- reading the records ------------------------------------------------------------------


def read_due_records(
    session_factory: sessionmaker[Session],
    targets: Targets,
    settings: Settings,
    client: httpx.Client,
    *,
    now: Callable[[], datetime],
    out_of_time: Callable[[], bool],
    before_each: Callable[[], str | None] = lambda: None,
) -> str | None:
    """Read the records of securities that look changed, then of those not read for a week.

    Return the code of a pause asked for by the provider. Other failures are recorded and left.
    """
    try:
        adapter = open_upstox_corporate_actions(session_factory, settings, client, now=now)
    except DomainError as exc:
        _log.info("Corporate actions are not read: %s", exc.code)
        return None
    with session_factory() as session:
        due = _due(session, [instrument_id for instrument_id, _ in targets], now())
    isins = dict(targets)
    in_a_row = 0
    for instrument_id in due[:READS_PER_JOB]:
        if out_of_time():
            return None
        if before_each() == ProviderBusyError.code:
            return ProviderBusyError.code
        try:
            records = adapter.fetch(isins[instrument_id])
            with session_factory() as session:
                store_records(session, instrument_id, records, settings, now())
                _registry.hold_approval(session, CORPORATE_ACTION_SOURCE)
                session.commit()
            in_a_row = 0
            continue
        except DomainError as exc:
            code, message = exc.code, exc.message
        except Exception as exc:
            # Only the type: a database error's text can contain prices.
            code, message = "unexpected_error", type(exc).__name__
        _log.warning("Corporate actions of %s were not read: %s", instrument_id, code)
        with session_factory() as session:
            session.add(_read_row(instrument_id, 0, now(), (code, message[:500])))
            session.commit()
        if code == ProviderBusyError.code:
            return code
        in_a_row += 1
        if code == SourceNotApprovedError.code or in_a_row >= MAX_FAILURES_IN_A_ROW:
            return None
    return None


def _due(session: Session, instrument_ids: Sequence[UUID], current: datetime) -> list[UUID]:
    """Changed-looking first, then never read, then the longest ago. One failure a day each."""
    reads: dict[str, dict[UUID, datetime]] = {status.value: {} for status in RunStatus}
    for instrument_id, status, read_at in session.execute(
        select(
            CorporateActionReadModel.instrument_id,
            CorporateActionReadModel.status,
            func.max(CorporateActionReadModel.read_at_utc),
        ).group_by(CorporateActionReadModel.instrument_id, CorporateActionReadModel.status)
    ):
        reads[status][instrument_id] = as_utc(read_at)
    signals: dict[UUID, datetime] = {}
    for instrument_id, found_at in (
        *session.execute(
            select(PriceBreakModel.instrument_id, func.max(PriceBreakModel.found_at_utc)).group_by(
                PriceBreakModel.instrument_id
            )
        ),
        *session.execute(
            select(
                HistoryRefreshModel.instrument_id, func.max(HistoryRefreshModel.requested_at_utc)
            )
            .where(HistoryRefreshModel.reason == "REWRITTEN")
            .group_by(HistoryRefreshModel.instrument_id)
        ),
    ):
        seen = as_utc(found_at)
        signals[instrument_id] = max(seen, signals.get(instrument_id, seen))

    never = datetime.min.replace(tzinfo=UTC)
    today = ist_midnight(to_ist(current).date())
    found: list[tuple[int, datetime, UUID]] = []
    for instrument_id in instrument_ids:
        if reads[RunStatus.FAILED.value].get(instrument_id, never) >= today:
            continue
        last = reads[RunStatus.SUCCEEDED.value].get(instrument_id, never)
        if last != never and signals.get(instrument_id, never) > last:
            found.append((0, last, instrument_id))
        elif last == never or current - last >= READ_EVERY:
            found.append((1, last, instrument_id))
    return [instrument_id for _, _, instrument_id in sorted(found, key=lambda item: item[:2])]


def _read_row(
    instrument_id: UUID, listed: int, current: datetime, error: tuple[str, str] | None = None
) -> CorporateActionReadModel:
    return CorporateActionReadModel(
        read_id=uuid4(),
        instrument_id=instrument_id,
        source_id=CORPORATE_ACTION_SOURCE,
        status=(RunStatus.FAILED if error else RunStatus.SUCCEEDED).value,
        listed=listed,
        error_code=error[0] if error else None,
        error_message=error[1] if error else None,
        read_at_utc=current,
    )


def store_records(
    session: Session,
    instrument_id: UUID,
    records: Sequence[ActionRecord],
    settings: Settings,
    current: datetime,
) -> None:
    """Add new records, mark the ones taken back, and settle what changed."""
    lock_scale(session, instrument_id)
    session.add(_read_row(instrument_id, len(records), current))
    active = {
        row.record_sha256: row
        for row in session.scalars(
            select(CorporateActionModel).where(
                CorporateActionModel.instrument_id == instrument_id,
                CorporateActionModel.owner_user_id.is_(None),
                CorporateActionModel.withdrawn_at_utc.is_(None),
            )
        )
    }
    sent = {record.record_sha256 for record in records}
    for record in records:
        if record.record_sha256 in active:
            continue
        session.add(
            CorporateActionModel(
                action_id=uuid4(),
                instrument_id=instrument_id,
                source_id=CORPORATE_ACTION_SOURCE,
                kind=record.kind.value,
                ex_date=record.ex_date,
                ratio=record.ratio,
                factor_numerator=record.factor.numerator if record.factor else None,
                factor_denominator=record.factor.denominator if record.factor else None,
                amount=record.amount,
                record=record.record,
                record_sha256=record.record_sha256,
                recorded_at_utc=current,
            )
        )
    oldest_expected = to_ist(current).date() - _STILL_LISTED
    for sha, row in active.items():
        # An empty answer proves nothing, so it takes nothing back.
        if sent and sha not in sent and row.ex_date >= oldest_expected:
            row.withdrawn_at_utc = current
    session.flush()
    settle_all(session, instrument_id, settings, current)


# --- deciding whether the provider already adjusted ------------------------------------------


def settle_all(
    session: Session, instrument_id: UUID, settings: Settings, current: datetime
) -> None:
    today = to_ist(current).date()
    for source_id, timeframe in FEEDS:
        start = history_start(settings, timeframe, today)
        _settle(session, instrument_id, source_id, timeframe, start, current, retest=False)
    _renew_breaks(session, instrument_id, current)


def after_download(
    session_factory: sessionmaker[Session],
    instrument_id: UUID,
    source_id: str,
    timeframe: str,
    settings: Settings,
    current: datetime,
) -> None:
    """Close a finished full download and decide the events that are still open."""
    today = to_ist(current).date()
    start = history_start(settings, timeframe, today)
    with session_factory() as session:
        lock_scale(session, instrument_id)
        refresh = newest_refresh(session, source_id, instrument_id)
        retest = refresh is not None and refresh.finished_at_utc is None
        if refresh is not None and retest:
            done = covered_until(session, source_id, instrument_id, timeframe, start=start)
            if done < today - timedelta(days=1):
                return
            refresh.finished_at_utc = current
            asked_at = as_utc(refresh.requested_at_utc)
            if refresh.reason == "NEW_EVENT" and not revised_since(
                session, source_id, instrument_id, asked_at
            ):
                refresh.left_out_day = None  # Nothing changed, so the old bar still fits.
            session.flush()
        _settle(session, instrument_id, source_id, timeframe, start, current, retest=retest)
        if timeframe == "1d":
            _renew_breaks(session, instrument_id, current)
        session.commit()


def _settle(
    session: Session,
    instrument_id: UUID,
    source_id: str,
    timeframe: str,
    start: date,
    current: datetime,
    *,
    retest: bool,
) -> None:
    """Decide each ex-date, newest first. Settled ones are tested again only after a full download,

    because between downloads a few rewritten days could look like a rewritten history.
    """
    scale = load_scale(session, instrument_id, source_id, current)
    if scale.refresh_open:
        return
    # What the provider applied for later events changes earlier prices too. None: not known.
    later: Fraction | None = Fraction(1)
    for ex_date in sorted(scale.events, reverse=True):
        if ex_date <= start:
            continue
        factor = scale.events[ex_date]
        state = scale.state(ex_date)
        if state not in SETTLED or retest:
            midnight = ist_midnight(ex_date)
            evidence: dict[str, str] = {}
            if factor is None:
                state, method = CheckState.UNCLEAR, "RECORD"
            elif has_runs_before(session, source_id, instrument_id, midnight):
                request_refresh(session, instrument_id, "NEW_EVENT", current, (source_id,))
                return
            elif covered_until(
                session,
                source_id,
                instrument_id,
                timeframe,
                start=start,
                after=midnight - timedelta(microseconds=1),
            ) < ex_date - timedelta(days=1):
                later = None
                continue  # The first download is not finished; it stays PENDING.
            else:
                state, method, evidence = _test(
                    session, instrument_id, source_id, timeframe, ex_date, factor, later
                )
            known = scale.checks.get(ex_date)
            if known is None or (known.state, known.method, known.factor) != (
                state,
                method,
                factor,
            ):
                session.add(
                    CorporateActionCheckModel(
                        instrument_id=instrument_id,
                        source_id=source_id,
                        ex_date=ex_date,
                        factor_numerator=factor.numerator if factor else None,
                        factor_denominator=factor.denominator if factor else None,
                        state=state.value,
                        method=method,
                        evidence=evidence,
                        formula_version=FORMULA_VERSION,
                        checked_at_utc=current,
                    )
                )
        if state not in SETTLED or factor is None:
            later = None
        elif later is not None and state is CheckState.ADJUSTED:
            later *= factor
    session.flush()


def _test(
    session: Session,
    instrument_id: UUID,
    source_id: str,
    timeframe: str,
    ex_date: date,
    factor: Fraction,
    later: Fraction | None,
) -> tuple[CheckState, str, dict[str, str]]:
    day = timedelta(days=1)
    if later is not None:
        window = (ex_date - _TEST_A_LOOK_BACK, ex_date - day)
        old = _days(session, instrument_id, source_id, timeframe, *window, ist_midnight(ex_date))
        new = {
            item.day: item.close
            for item in _days(session, instrument_id, source_id, timeframe, *window)
        }
        # Later events are divided out, so that only this one is left.
        pairs = [
            (item.close * later.numerator / later.denominator, new[item.day])
            for item in old[-TEST_A_DAYS:]
        ]
        state = check_by_rewrite(pairs, factor)
        if state is not None:
            return state, "REWRITE", {"days": str(len(pairs)), "later_factor": str(later)}
    reach = timedelta(days=TEST_B_DAYS)
    near = _days(session, instrument_id, source_id, timeframe, ex_date - reach, ex_date + reach)
    before = [item for item in near if item.day < ex_date]
    after = [item for item in near if item.day >= ex_date]
    evidence: dict[str, str] = {}
    if before and after:
        evidence = {
            "previous_day": str(before[-1].day),
            "previous_close": str(before[-1].close),
            "first_day": str(after[0].day),
            "first_open": str(after[0].open),
        }
    state = check_by_gap(
        before[-1].close if before else None, after[0].open if after else None, factor
    )
    return state, "GAP", evidence


def _days(
    session: Session,
    instrument_id: UUID,
    source_id: str,
    timeframe: str,
    first: date,
    last: date,
    stored_before: datetime | None = None,
) -> list[DayPrices]:
    """First open and last close per India day, from the newest revisions, oldest day first."""
    days: list[DayPrices] = []
    if timeframe == "1d":
        eod = PriceBarEodModel
        rows = session.execute(
            select(eod.trade_date_ist, eod.revision, eod.open, eod.close)
            .where(
                eod.instrument_id == instrument_id,
                eod.source_id == source_id,
                eod.trade_date_ist >= first,
                eod.trade_date_ist <= last,
                *((eod.ingested_at_utc < stored_before,) if stored_before else ()),
            )
            .order_by(eod.trade_date_ist, eod.revision)
        )
        newest = {day: DayPrices(day, opened, close) for day, _, opened, close in rows}
        return list(newest.values())
    intraday = PriceBarIntraday15mModel
    bars = session.execute(
        select(intraday.bar_start_utc, intraday.revision, intraday.open, intraday.close)
        .where(
            intraday.instrument_id == instrument_id,
            intraday.source_id == source_id,
            intraday.bar_start_utc >= ist_midnight(first),
            intraday.bar_start_utc < ist_midnight(last + timedelta(days=1)),
            *((intraday.ingested_at_utc < stored_before,) if stored_before else ()),
        )
        .order_by(intraday.bar_start_utc, intraday.revision)
    )
    by_start = {as_utc(start): (opened, close) for start, _, opened, close in bars}
    for start, (opened, close) in by_start.items():
        day = to_ist(start).date()
        if days and days[-1].day == day:
            days[-1] = days[-1]._replace(close=close)
        else:
            days.append(DayPrices(day, opened, close))
    return days


def _renew_breaks(session: Session, instrument_id: UUID, current: datetime) -> None:
    """Work out the open jumps of the daily series again. Jumps already listed keep their date."""
    source_id, timeframe = FEEDS[0]
    scale = load_scale(session, instrument_id, source_id, current)
    if scale.refresh_open:
        return
    days = _days(session, instrument_id, source_id, timeframe, date.min, to_ist(current).date())
    jumps = open_jumps(days, scale.applied(), scale.answers)
    known: dict[date, datetime] = {
        row.day: row.found_at_utc
        for row in session.execute(
            select(PriceBreakModel.day, PriceBreakModel.found_at_utc).where(
                PriceBreakModel.instrument_id == instrument_id,
                PriceBreakModel.source_id == source_id,
            )
        )
    }
    if not jumps and not known:
        return
    session.execute(
        delete(PriceBreakModel).where(
            PriceBreakModel.instrument_id == instrument_id, PriceBreakModel.source_id == source_id
        ),
        execution_options={"synchronize_session": False},
    )
    session.expire_all()
    for jump in jumps:
        session.add(
            PriceBreakModel(
                instrument_id=instrument_id,
                source_id=source_id,
                day=jump.day,
                previous_day=jump.previous_day,
                ratio=Decimal(jump.ratio.numerator) / jump.ratio.denominator,
                found_at_utc=known.get(jump.day, current),
            )
        )
    session.flush()


# --- the owner's view and answers -------------------------------------------------------------


def list_actions(
    session: Session, instrument_id: UUID, *, viewer_user_id: UUID, current: datetime
) -> CorporateActionsContract:
    """All records of one security, withdrawn ones included, and the newest check of each date."""
    require_viewer(session, CORPORATE_ACTION_SOURCE, viewer_user_id)
    rows = session.scalars(
        select(CorporateActionModel)
        .where(CorporateActionModel.instrument_id == instrument_id)
        .order_by(CorporateActionModel.ex_date.desc(), CorporateActionModel.recorded_at_utc.desc())
    ).all()
    checks = []
    records_from = None
    for source_id, _ in FEEDS:
        scale = load_scale(session, instrument_id, source_id, current)
        records_from = scale.records_from
        for ex_date, factor in sorted(scale.events.items(), reverse=True):
            check = scale.checks.get(ex_date)
            if check is None or check.factor != factor:
                continue  # Still pending.
            checks.append(
                AdjustmentCheckContract(
                    source_id=source_id,
                    ex_date=ex_date,
                    price_factor=str(factor) if factor is not None else None,
                    state=check.state,
                    method=check.method,
                    formula_version=FORMULA_VERSION,
                    checked_at=check.checked_at,
                )
            )
    last_read = session.scalar(
        select(func.max(CorporateActionReadModel.read_at_utc)).where(
            CorporateActionReadModel.instrument_id == instrument_id,
            CorporateActionReadModel.status == RunStatus.SUCCEEDED.value,
        )
    )
    return CorporateActionsContract(
        instrument_id=instrument_id,
        records_from=records_from,
        last_read_at=as_utc(last_read) if last_read else None,
        actions=tuple(_to_contract(row) for row in rows),
        checks=tuple(checks),
    )


def list_breaks(
    session: Session, *, viewer_user_id: UUID, limit: int = 50, offset: int = 0
) -> PriceBreakPage:
    """Unexplained jumps waiting for the owner, newest day first."""
    source_id = FEEDS[0][0]
    require_viewer(session, source_id, viewer_user_id)
    wanted = select(PriceBreakModel).where(PriceBreakModel.source_id == source_id)
    rows = session.scalars(
        wanted.order_by(PriceBreakModel.day.desc(), PriceBreakModel.instrument_id)
        .limit(limit)
        .offset(offset)
    )
    return PriceBreakPage(
        items=tuple(
            PriceBreakContract(
                instrument_id=row.instrument_id,
                day=row.day,
                previous_day=row.previous_day,
                ratio=row.ratio,
                found_at=as_utc(row.found_at_utc),
            )
            for row in rows
        ),
        total=session.scalar(select(func.count()).select_from(wanted.subquery())) or 0,
        limit=limit,
        offset=offset,
    )


def record_owner_action(
    session: Session,
    request: OwnerActionRequest,
    settings: Settings,
    *,
    owner_user_id: UUID,
    current: datetime,
) -> CorporateActionContract:
    """Add a split or bonus from the owner. It replaces the provider's for that kind and date."""
    require_viewer(session, CORPORATE_ACTION_SOURCE, owner_user_id)
    if request.ex_date > to_ist(current).date():
        raise ValidationError("The ex-date cannot be in the future.")
    first, second = parse_ratio(request.ratio)
    factor = (split_factor if request.kind is CorporateActionKind.SPLIT else bonus_factor)(
        first, second
    )
    if factor == 1:
        raise ValidationError("This ratio changes nothing.")
    lock_scale(session, request.instrument_id)
    for row in session.scalars(
        select(CorporateActionModel).where(
            CorporateActionModel.instrument_id == request.instrument_id,
            CorporateActionModel.kind == request.kind.value,
            CorporateActionModel.ex_date == request.ex_date,
            CorporateActionModel.owner_user_id.is_not(None),
            CorporateActionModel.withdrawn_at_utc.is_(None),
        )
    ):
        row.withdrawn_at_utc = current
    added = CorporateActionModel(
        action_id=uuid4(),
        instrument_id=request.instrument_id,
        source_id=CORPORATE_ACTION_SOURCE,
        kind=request.kind.value,
        ex_date=request.ex_date,
        ratio=request.ratio.strip(),
        factor_numerator=factor.numerator,
        factor_denominator=factor.denominator,
        owner_user_id=owner_user_id,
        source_url=request.source_url,
        reason=request.reason,
        recorded_at_utc=current,
    )
    session.add(added)
    session.flush()
    settle_all(session, request.instrument_id, settings, current)
    _log_answer(session, owner_user_id)
    session.commit()
    return _to_contract(added)


def withdraw_owner_action(
    session: Session,
    action_id: UUID,
    settings: Settings,
    *,
    owner_user_id: UUID,
    current: datetime,
) -> CorporateActionContract:
    """Take back a record made by the owner. Provider records cannot be withdrawn by hand."""
    require_viewer(session, CORPORATE_ACTION_SOURCE, owner_user_id)
    row = session.get(CorporateActionModel, action_id)
    if row is None or row.owner_user_id is None:
        raise NotFoundError("There is no record of yours with this ID.")
    if row.withdrawn_at_utc is not None:
        raise ConflictError("This record is already withdrawn.")
    lock_scale(session, row.instrument_id)
    row.withdrawn_at_utc = current
    session.flush()
    settle_all(session, row.instrument_id, settings, current)
    _log_answer(session, owner_user_id)
    session.commit()
    return _to_contract(row)


def settle_by_owner(
    session: Session, request: OwnerCheckRequest, *, owner_user_id: UUID, current: datetime
) -> None:
    """Record the owner's decision for both feeds. The next full download tests it again."""
    require_viewer(session, CORPORATE_ACTION_SOURCE, owner_user_id)
    lock_scale(session, request.instrument_id)
    for source_id, _ in FEEDS:
        scale = load_scale(session, request.instrument_id, source_id, current)
        factor = scale.events.get(request.ex_date)
        if factor is None:
            raise NotFoundError("There is no usable split or bonus on this date.")
        if scale.refresh_open:
            raise ConflictError("This security's history is being downloaded again. Try later.")
        state = CheckState.ADJUSTED if request.already_adjusted else CheckState.NOT_ADJUSTED
        session.add(
            CorporateActionCheckModel(
                instrument_id=request.instrument_id,
                source_id=source_id,
                ex_date=request.ex_date,
                factor_numerator=factor.numerator,
                factor_denominator=factor.denominator,
                state=state.value,
                method="OWNER",
                evidence={},
                formula_version=FORMULA_VERSION,
                owner_user_id=owner_user_id,
                source_url=request.source_url,
                reason=request.reason,
                checked_at_utc=current,
            )
        )
    session.flush()
    _renew_breaks(session, request.instrument_id, current)
    _log_answer(session, owner_user_id)
    session.commit()


def answer_move(
    session: Session, request: OwnerMoveRequest, *, owner_user_id: UUID, current: datetime
) -> None:
    """Record whether an open jump was a real move, or take such an answer back."""
    source_id = FEEDS[0][0]
    require_viewer(session, source_id, owner_user_id)
    lock_scale(session, request.instrument_id)
    if request.is_real:
        ratio = session.scalar(
            select(PriceBreakModel.ratio).where(
                PriceBreakModel.instrument_id == request.instrument_id,
                PriceBreakModel.source_id == source_id,
                PriceBreakModel.day == request.day,
            )
        )
    else:
        scale = load_scale(session, request.instrument_id, source_id, current)
        ratio = scale.answers.get(request.day)
    if ratio is None:
        raise NotFoundError("There is no such jump or answer on this date.")
    session.add(
        PriceMoveAnswerModel(
            instrument_id=request.instrument_id,
            day=request.day,
            ratio=ratio,
            is_real=request.is_real,
            reason=request.reason,
            owner_user_id=owner_user_id,
            answered_at_utc=current,
        )
    )
    session.flush()
    _renew_breaks(session, request.instrument_id, current)
    _log_answer(session, owner_user_id)
    session.commit()


def _log_answer(session: Session, owner_user_id: UUID) -> None:
    record_audit_event(
        session, AuditEvent.PRICE_ANSWER, user_id=owner_user_id, actor_user_id=owner_user_id
    )


def _to_contract(row: CorporateActionModel) -> CorporateActionContract:
    factor = to_fraction(row.factor_numerator, row.factor_denominator)
    return CorporateActionContract(
        action_id=row.action_id,
        instrument_id=row.instrument_id,
        kind=CorporateActionKind(row.kind),
        ex_date=row.ex_date,
        ratio=row.ratio,
        price_factor=str(factor) if factor is not None else None,
        dividend_per_share=row.amount,
        recorded_by_owner=row.owner_user_id is not None,
        source_url=row.source_url,
        reason=row.reason,
        recorded_at=as_utc(row.recorded_at_utc),
        withdrawn_at=as_utc(row.withdrawn_at_utc) if row.withdrawn_at_utc else None,
    )
