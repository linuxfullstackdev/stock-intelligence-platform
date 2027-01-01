"""Which downloads still count, and when a whole history must be fetched again (C4)."""

from collections.abc import Collection
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sip_platform.domains.market_data.contracts import RunStatus
from sip_platform.domains.market_data.models import HistoryRefreshModel, IngestionRunModel
from sip_platform.shared_finance.timezones import IST_ZONE, ensure_utc

FEEDS = (("upstox_eod", "1d"), ("upstox_15m", "15m"))


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else ensure_utc(value)


def ist_midnight(day: date) -> datetime:
    return datetime.combine(day, time(0), IST_ZONE).astimezone(UTC)


def lock(session: Session, name: str) -> None:
    """Hold a named PostgreSQL lock until the transaction ends."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(name, 0))))


def lock_scale(session: Session, instrument_id: UUID) -> None:
    """Downloads, checks and the owner's answers must not decide about one security at once."""
    lock(session, f"price-scale:{instrument_id}")


def newest_refresh(
    session: Session, source_id: str, instrument_id: UUID
) -> HistoryRefreshModel | None:
    return session.scalar(
        select(HistoryRefreshModel)
        .where(
            HistoryRefreshModel.source_id == source_id,
            HistoryRefreshModel.instrument_id == instrument_id,
        )
        .order_by(HistoryRefreshModel.requested_at_utc.desc(), HistoryRefreshModel.refresh_id)
        .limit(1)
    )


def request_refresh(
    session: Session, instrument_id: UUID, reason: str, current: datetime, sources: Collection[str]
) -> None:
    """Ask for a whole new download in the caller's transaction. Earlier runs stop counting."""
    for source_id in sources:
        previous = newest_refresh(session, source_id, instrument_id)
        if previous is not None and previous.finished_at_utc is None:
            previous.finished_at_utc = current  # Replaced by the newer request below.
        session.add(
            HistoryRefreshModel(
                refresh_id=uuid4(),
                instrument_id=instrument_id,
                source_id=source_id,
                reason=reason,
                requested_at_utc=current,
            )
        )
    session.flush()


def open_refreshes(session: Session, source_id: str) -> set[UUID]:
    return set(
        session.scalars(
            select(HistoryRefreshModel.instrument_id).where(
                HistoryRefreshModel.source_id == source_id,
                HistoryRefreshModel.finished_at_utc.is_(None),
            )
        )
    )


def covered_until(
    session: Session,
    source_id: str,
    instrument_id: UUID,
    timeframe: str,
    *,
    start: date,
    after: datetime | None = None,
) -> date:
    """Last day of the unbroken stretch of successful runs from `start`, or the day before it.

    Runs started up to the newest refresh request, or up to `after`, do not count.
    """
    refresh = newest_refresh(session, source_id, instrument_id)
    cutoffs = [as_utc(refresh.requested_at_utc)] if refresh is not None else []
    if after is not None:
        cutoffs.append(after)
    done = start - timedelta(days=1)
    statement = select(IngestionRunModel.from_date, IngestionRunModel.to_date).where(
        IngestionRunModel.source_id == source_id,
        IngestionRunModel.instrument_id == instrument_id,
        IngestionRunModel.timeframe == timeframe,
        IngestionRunModel.status == RunStatus.SUCCEEDED.value,
        IngestionRunModel.to_date >= start,
    )
    if cutoffs:
        statement = statement.where(IngestionRunModel.started_at_utc > max(cutoffs))
    for first, last in session.execute(statement.order_by(IngestionRunModel.from_date)):
        if first > done + timedelta(days=1):
            break
        done = max(done, last)
    return done


def revised_since(session: Session, source_id: str, instrument_id: UUID, moment: datetime) -> bool:
    """Whether any run started after `moment` changed a stored bar."""
    return bool(
        session.scalar(
            select(func.sum(IngestionRunModel.revised)).where(
                IngestionRunModel.source_id == source_id,
                IngestionRunModel.instrument_id == instrument_id,
                IngestionRunModel.started_at_utc > moment,
            )
        )
    )


def has_runs_before(
    session: Session, source_id: str, instrument_id: UUID, moment: datetime
) -> bool:
    """Whether prices still in use may come from a run started before `moment`.

    Failed runs count too, because each response is stored as it arrives.
    """
    refresh = newest_refresh(session, source_id, instrument_id)
    statement = (
        select(func.count())
        .select_from(IngestionRunModel)
        .where(
            IngestionRunModel.source_id == source_id,
            IngestionRunModel.instrument_id == instrument_id,
            IngestionRunModel.started_at_utc < moment,
        )
    )
    if refresh is not None:
        statement = statement.where(
            IngestionRunModel.started_at_utc > as_utc(refresh.requested_at_utc)
        )
    return bool(session.scalar(statement))
