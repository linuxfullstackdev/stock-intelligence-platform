"""Latest prices, refreshed every 15 minutes and kept apart from completed days (C7)."""

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4

import httpx
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.config import Settings
from sip_platform.core.exceptions import DomainError
from sip_platform.domains.market_data.adapters.base import Quote
from sip_platform.domains.market_data.contracts import (
    LatestPriceContract,
    LatestPriceRunContract,
    RunStatus,
)
from sip_platform.domains.market_data.models import LatestPriceModel, LatestPriceRunModel
from sip_platform.domains.market_data.prices import require_viewer
from sip_platform.domains.market_data.providers import LATEST_PRICE_SOURCE, open_upstox_quotes
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp
from sip_platform.shared_finance.timezones import IST_ZONE, ensure_utc, to_ist

_log = logging.getLogger(__name__)
_registry = SourceRegistryService()
Targets = Sequence[tuple[UUID, str]]
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)
_LAST_REFRESH = time(15, 45)  # After the close, so the day's final figures are caught.
REFRESH_EVERY = timedelta(minutes=15)
RETRY_AFTER = timedelta(minutes=5)
OLD_AFTER = timedelta(minutes=30)  # Approved by the owner on 2026-12-29.


def refresh_if_due(
    session_factory: sessionmaker[Session],
    targets: Callable[[], Targets],
    settings: Settings,
    client: httpx.Client,
    *,
    now: Callable[[], datetime],
) -> str | None:
    """Refresh every security once per quarter hour. Return None when nothing was due.

    Otherwise return "refreshed" or the error code. The caller must hold the price job's lock.
    """
    started = now()
    slot = _current_slot(started)
    if slot is None:
        return None
    with session_factory() as session:
        if not _is_due(session, slot, started):
            return None
    try:
        adapter = open_upstox_quotes(session_factory, settings, client, now=now)
    except DomainError:
        return None  # Not approved or no token. Nothing was asked of the provider.

    counts = {"priced": 0, "not_priced": 0, "rejected": 0}
    try:
        ids = {isin: instrument_id for instrument_id, isin in targets()}
        quotes: dict[str, Quote] = {}
        for batch in adapter.fetch(list(ids)):
            quotes.update(batch.quotes)
            counts["not_priced"] += batch.not_priced
            counts["rejected"] += batch.rejected
        counts["priced"] = len(quotes)
        with session_factory() as session:
            _replace(session, {ids[isin]: quote for isin, quote in quotes.items()})
            _registry.hold_approval(session, LATEST_PRICE_SOURCE)
            session.add(_run(started, now(), counts))
            session.commit()
        return "refreshed"
    except DomainError as exc:
        code, message = exc.code, exc.message
    except Exception as exc:
        # Only the type: a database error's text can contain the prices.
        code, message = "unexpected_error", type(exc).__name__
    _log.warning("Latest prices were not refreshed: %s", code)
    with session_factory() as session:
        session.add(_run(started, now(), {**counts, "priced": 0}, (code, message[:500])))
        session.commit()
    return code


def _current_slot(current: datetime) -> datetime | None:
    """Start of the newest quarter hour to refresh for. After the close it stays at 15:45."""
    local = to_ist(current)
    if local.time() < MARKET_OPEN:
        return None
    first = datetime.combine(local.date(), MARKET_OPEN, IST_ZONE)
    last = datetime.combine(local.date(), _LAST_REFRESH, IST_ZONE)
    return min(first + (local - first) // REFRESH_EVERY * REFRESH_EVERY, last).astimezone(UTC)


def _is_due(session: Session, slot: datetime, current: datetime) -> bool:
    newest = {
        status: _utc(started)
        for status, started in session.execute(
            select(LatestPriceRunModel.status, func.max(LatestPriceRunModel.started_at_utc))
            .where(LatestPriceRunModel.started_at_utc >= slot)
            .group_by(LatestPriceRunModel.status)
        )
    }
    if RunStatus.SUCCEEDED.value in newest:
        return False
    failed = newest.get(RunStatus.FAILED.value)
    return failed is None or current - failed >= RETRY_AFTER


def _replace(session: Session, quotes: dict[UUID, Quote]) -> None:
    """Only the newest figures are kept. A security without a new quote keeps its old row."""
    if not quotes:
        return
    session.execute(
        delete(LatestPriceModel).where(
            LatestPriceModel.source_id == LATEST_PRICE_SOURCE,
            LatestPriceModel.instrument_id.in_(quotes),
        )
    )
    session.execute(
        insert(LatestPriceModel),
        [
            {
                "instrument_id": instrument_id,
                "source_id": LATEST_PRICE_SOURCE,
                "freshness_tier": FreshnessTier.DELAYED_15M.value,
                "last_price": quote.last_price,
                "last_trade_at_utc": quote.last_trade_at,
                "trade_date_ist": quote.trade_date,
                "open": quote.open,
                "high": quote.high,
                "low": quote.low,
                "volume": quote.volume,
                "fetched_at_utc": quote.fetched_at,
            }
            for instrument_id, quote in quotes.items()
        ],
    )


def _run(
    started: datetime,
    finished: datetime,
    counts: dict[str, int],
    error: tuple[str, str] | None = None,
) -> LatestPriceRunModel:
    return LatestPriceRunModel(
        run_id=uuid4(),
        source_id=LATEST_PRICE_SOURCE,
        status=(RunStatus.FAILED if error else RunStatus.SUCCEEDED).value,
        error_code=error[0] if error else None,
        error_message=error[1] if error else None,
        started_at_utc=started,
        finished_at_utc=finished,
        **counts,
    )


def is_old(fetched_at: datetime, current: datetime) -> bool:
    """True when more than 30 minutes of market time passed without an update.

    Outside market hours the last weekday's close counts. Exchange holidays are not known here.
    """
    local = to_ist(current)
    day, until = local.date(), min(local.time(), MARKET_CLOSE)
    just_opened = local < datetime.combine(day, MARKET_OPEN, IST_ZONE) + OLD_AFTER
    if just_opened or not _is_weekday(day):
        day, until = _previous_weekday(day), MARKET_CLOSE
    return fetched_at < datetime.combine(day, until, IST_ZONE) - OLD_AFTER


def _is_weekday(day: date) -> bool:
    return day.weekday() < 5


def _previous_weekday(day: date) -> date:
    day -= timedelta(days=1)
    while not _is_weekday(day):
        day -= timedelta(days=1)
    return day


def read_latest(
    session: Session, instrument_ids: Sequence[UUID], *, viewer_user_id: UUID, current: datetime
) -> tuple[LatestPriceContract, ...]:
    """Securities without a price are left out."""
    require_viewer(session, LATEST_PRICE_SOURCE, viewer_user_id)
    rows = session.scalars(
        select(LatestPriceModel)
        .where(
            LatestPriceModel.source_id == LATEST_PRICE_SOURCE,
            LatestPriceModel.instrument_id.in_(instrument_ids),
        )
        .order_by(LatestPriceModel.instrument_id)
    )
    return tuple(_to_contract(row, current) for row in rows)


def list_refreshes(
    session: Session, *, viewer_user_id: UUID, limit: int = 20
) -> tuple[LatestPriceRunContract, ...]:
    """Newest first. Counts and errors only, no prices."""
    require_viewer(session, LATEST_PRICE_SOURCE, viewer_user_id)
    rows = session.scalars(
        select(LatestPriceRunModel)
        .order_by(LatestPriceRunModel.started_at_utc.desc(), LatestPriceRunModel.run_id)
        .limit(limit)
    )
    return tuple(
        LatestPriceRunContract(
            run_id=row.run_id,
            status=RunStatus(row.status),
            priced=row.priced,
            not_priced=row.not_priced,
            rejected=row.rejected,
            error_code=row.error_code,
            error_message=row.error_message,
            started_at=_utc(row.started_at_utc),
            finished_at=_utc(row.finished_at_utc),
        )
        for row in rows
    )


def _to_contract(row: LatestPriceModel, current: datetime) -> LatestPriceContract:
    fetched_at = _utc(row.fetched_at_utc)
    close = datetime.combine(row.trade_date_ist, MARKET_CLOSE, IST_ZONE)
    return LatestPriceContract(
        instrument_id=row.instrument_id,
        last_price=row.last_price,
        trade_date=row.trade_date_ist,
        open=row.open,
        high=row.high,
        low=row.low,
        volume=row.volume,
        day_unfinished=row.open is not None and fetched_at < close,
        is_old=is_old(fetched_at, current),
        provenance=ProvenanceStamp(
            source_id=row.source_id,
            freshness_tier=FreshnessTier(row.freshness_tier),
            source_timestamp=_utc(row.last_trade_at_utc),
            ingestion_timestamp=fetched_at,
            adjustment_basis="UNCONFIRMED",
        ),
    )


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else ensure_utc(value)
