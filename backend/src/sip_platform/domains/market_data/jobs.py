"""Scheduled price download: bounded in time, resumable, and one at a time per provider (C3)."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, time
from time import monotonic
from typing import NamedTuple
from uuid import UUID

import httpx
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.config import Settings
from sip_platform.core.exceptions import DomainError
from sip_platform.domains.instruments.contracts import (
    InstrumentMasterPort,
    ListingStatus,
    SecurityType,
)
from sip_platform.domains.market_data.contracts import BarRequest, IngestionRunPage, RunStatus
from sip_platform.domains.market_data.corporate_actions import (
    after_download,
    history_start,
    read_due_records,
)
from sip_platform.domains.market_data.errors import ProviderBusyError, SourceNotApprovedError
from sip_platform.domains.market_data.history import FEEDS, open_refreshes
from sip_platform.domains.market_data.ingestion import ingest_prices, next_range, run_to_contract
from sip_platform.domains.market_data.latest_prices import refresh_if_due
from sip_platform.domains.market_data.models import IngestionRunModel
from sip_platform.domains.market_data.providers import open_upstox
from sip_platform.domains.market_data.security_list import load_if_due
from sip_platform.shared_finance.timezones import IST_ZONE, to_ist

_log = logging.getLogger(__name__)
_FEEDS = FEEDS
_PAGE = 500
# The job runs every 30 minutes and must finish before the next one is due.
TIME_BUDGET_SECONDS = 20 * 60
MAX_FAILURES_PER_DAY = 3  # Per instrument and feed. The failed runs stay listed.
MAX_FAILURES_IN_A_ROW = 5  # Suggests the provider is down or the token has expired.
_PRICED = frozenset({SecurityType.EQUITY, SecurityType.ETF, SecurityType.REIT_INVIT})


class JobSummary(NamedTuple):
    """Counts only, so it is safe to log."""

    outcome: str
    succeeded: int = 0
    failed: int = 0


def run_price_job(
    session_factory: sessionmaker[Session],
    instruments: InstrumentMasterPort,
    settings: Settings,
    client: httpx.Client,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
    clock: Callable[[], float] = monotonic,
) -> JobSummary:
    """Bring every active NSE security up to yesterday, daily prices first."""
    if not settings.price_ingestion_enabled:
        return JobSummary("disabled")
    deadline = clock() + TIME_BUDGET_SECONDS
    with _only_one(session_factory, "price-ingestion:upstox") as acquired:
        if not acquired:
            return JobSummary("already_running")
        succeeded = failed = 0
        outcome = "finished"
        listed = load_if_due(session_factory, instruments, client, now=now)
        if listed is not None and listed.error_code == ProviderBusyError.code:
            return JobSummary("provider_busy")
        with session_factory() as session:
            targets = _targets(session, instruments)
        # Before the prices, so a new split or bonus starts its full download in this job.
        paused = read_due_records(
            session_factory,
            targets,
            settings,
            client,
            now=now,
            out_of_time=lambda: clock() >= deadline,
            before_each=lambda: refresh_if_due(
                session_factory, lambda: targets, settings, client, now=now
            ),
        )
        if paused is not None:
            return JobSummary("provider_busy")
        for source_id, timeframe in _FEEDS:
            try:
                adapter = open_upstox(session_factory, source_id, settings, client, now=now)
            except DomainError as exc:
                _log.warning("Feed %s cannot be opened: %s", source_id, exc.code)
                outcome = "feed_unavailable"
                continue
            with session_factory() as session:
                refreshing = open_refreshes(session, source_id)
            in_a_row = 0
            for instrument_id, isin in targets:
                if clock() >= deadline:
                    return JobSummary("out_of_time", succeeded, failed)
                # The latest prices take turns with the history, inside the same request limit.
                refreshed = refresh_if_due(
                    session_factory, lambda: targets, settings, client, now=now
                )
                if refreshed == ProviderBusyError.code:
                    return JobSummary("provider_busy", succeeded, failed)
                current = now()
                today = to_ist(current).date()
                with session_factory() as session:
                    if _failures_today(session, source_id, instrument_id, timeframe, current) >= (
                        MAX_FAILURES_PER_DAY
                    ):
                        continue
                    dates = next_range(
                        session,
                        source_id,
                        instrument_id,
                        timeframe,
                        today_ist=today,
                        backfill_days=(today - history_start(settings, timeframe, today)).days,
                    )
                if dates is None:
                    # Complete, but an earlier job was stopped before it could say so.
                    if instrument_id in refreshing:
                        _settle(session_factory, instrument_id, source_id, timeframe, settings, now)
                    continue
                request = BarRequest.model_validate(
                    {
                        "instrument_id": instrument_id,
                        "isin": isin,
                        "timeframe": timeframe,
                        "from_date": dates[0],
                        "to_date": dates[1],
                    }
                )
                try:
                    run = ingest_prices(
                        session_factory,
                        adapter,
                        instruments,
                        request,
                        now=now,
                        out_of_time=lambda: clock() >= deadline,
                    )
                    ok, code = run.status is RunStatus.SUCCEEDED, run.error_code
                except DomainError as exc:
                    _log.warning(
                        "Download of %s from %s refused before it started: %s",
                        instrument_id,
                        source_id,
                        exc.code,
                    )
                    ok, code = False, exc.code
                except Exception as exc:
                    # Only the type: a database error's text can contain the prices.
                    _log.error("Price ingestion hit an unexpected %s", type(exc).__name__)
                    ok, code = False, "unexpected_error"
                if ok:
                    succeeded, in_a_row = succeeded + 1, 0
                    if run.to_date < request.to_date:  # Stopped part-way; the next job continues.
                        return JobSummary("out_of_time", succeeded, failed)
                    _settle(session_factory, instrument_id, source_id, timeframe, settings, now)
                    continue
                failed, in_a_row = failed + 1, in_a_row + 1
                if code == ProviderBusyError.code:  # It blocks the account, so both feeds stop.
                    _log.error("The provider is refusing requests; the next job tries again")
                    return JobSummary("provider_busy", succeeded, failed)
                if code == SourceNotApprovedError.code or in_a_row >= MAX_FAILURES_IN_A_ROW:
                    _log.error("Feed %s stopped after error %s", source_id, code)
                    outcome = "feed_stopped"
                    break
        return JobSummary(outcome, succeeded, failed)


def _settle(
    session_factory: sessionmaker[Session],
    instrument_id: UUID,
    source_id: str,
    timeframe: str,
    settings: Settings,
    now: Callable[[], datetime],
) -> None:
    """Decide splits and bonuses after a download. A failure leaves them open, which is safe."""
    try:
        after_download(session_factory, instrument_id, source_id, timeframe, settings, now())
    except Exception as exc:
        # Only the type: a database error's text can contain the prices.
        _log.error("The price scale of %s was not settled: %s", instrument_id, type(exc).__name__)


def run_latest_price_job(
    session_factory: sessionmaker[Session],
    instruments: InstrumentMasterPort,
    settings: Settings,
    client: httpx.Client,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
) -> str:
    """Refresh the latest prices when no history download is running to do it."""
    if not settings.price_ingestion_enabled:
        return "disabled"

    def targets() -> list[tuple[UUID, str]]:
        with session_factory() as session:
            return _targets(session, instruments)

    with _only_one(session_factory, "price-ingestion:upstox") as acquired:
        if not acquired:
            return "already_running"
        return refresh_if_due(session_factory, targets, settings, client, now=now) or "not_due"


@contextmanager
def _only_one(session_factory: sessionmaker[Session], name: str) -> Iterator[bool]:
    """Hold a database lock for the whole job. It is released even if the process dies."""
    with session_factory() as session:
        bind = session.get_bind()
    if bind.dialect.name != "postgresql":
        yield True
        return
    engine = bind if isinstance(bind, Engine) else bind.engine
    key = func.hashtextextended(name, 0)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        acquired = bool(connection.scalar(select(func.pg_try_advisory_lock(key))))
        try:
            yield acquired
        finally:
            if acquired:
                connection.execute(select(func.pg_advisory_unlock(key)))


def _targets(session: Session, instruments: InstrumentMasterPort) -> list[tuple[UUID, str]]:
    """Active NSE securities with an ISIN. Synthetic ones never reach a real provider."""
    found: dict[UUID, str] = {}
    offset = 0
    while True:
        page = instruments.search(session, exchange="NSE", limit=_PAGE, offset=offset)
        for item in page.items:
            if (
                item.isin is not None
                and not item.is_synthetic
                and item.status is ListingStatus.ACTIVE
                and item.security_type in _PRICED
            ):
                found[item.instrument_id] = item.isin
        offset += _PAGE
        if offset >= page.total:
            return list(found.items())


def _failures_today(
    session: Session, source_id: str, instrument_id: UUID, timeframe: str, current: datetime
) -> int:
    midnight = datetime.combine(to_ist(current).date(), time(0), IST_ZONE).astimezone(UTC)
    count = session.scalar(
        select(func.count())
        .select_from(IngestionRunModel)
        .where(
            IngestionRunModel.source_id == source_id,
            IngestionRunModel.instrument_id == instrument_id,
            IngestionRunModel.timeframe == timeframe,
            IngestionRunModel.status == RunStatus.FAILED.value,
            IngestionRunModel.started_at_utc >= midnight,
        )
    )
    return count or 0


def list_runs(
    session: Session,
    *,
    status: RunStatus | None = None,
    source_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> IngestionRunPage:
    """List runs, newest first, so failures can be found and followed up."""
    stmt = select(IngestionRunModel)
    if status is not None:
        stmt = stmt.where(IngestionRunModel.status == status.value)
    if source_id is not None:
        stmt = stmt.where(IngestionRunModel.source_id == source_id)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(IngestionRunModel.started_at_utc.desc(), IngestionRunModel.run_id)
        .limit(limit)
        .offset(offset)
    )
    return IngestionRunPage(
        items=tuple(run_to_contract(row) for row in rows), total=total, limit=limit, offset=offset
    )
