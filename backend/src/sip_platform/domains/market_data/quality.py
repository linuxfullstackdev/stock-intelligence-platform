"""Daily data-quality report on stored prices (SIP-25 / C5). It reads prices, never changes them.

The owner approved the limits on 2026-12-28; `docs/tasks/data-quality.md` explains them. The work
is done in PostgreSQL, so prices are compared as exact NUMERIC and never loaded into Python.
"""

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.exceptions import DomainError, NotFoundError
from sip_platform.domains.instruments.contracts import InstrumentMasterPort
from sip_platform.domains.market_data.contracts import (
    QualityIssueContract,
    QualityIssueKind,
    QualityIssuePage,
    QualityReportContract,
)
from sip_platform.domains.market_data.jobs import _FEEDS, _only_one, _targets
from sip_platform.domains.market_data.models import QualityIssueModel, QualityReportModel
from sip_platform.domains.market_data.prices import require_viewer
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.timezones import ensure_utc, to_ist

_log = logging.getLogger(__name__)
_registry = SourceRegistryService()

DEADLINE_HOUR = 10  # India time, on the day after the trading day.
FULL_SESSION_BARS = 25  # 09:15 to 15:30 in 15-minute bars.
LARGE_MOVE = Decimal("0.20")
KEEP_ISSUES_DAYS = 7  # Older reports keep their counts only.
_BATCH = 100

_DAILY = "SELECT instrument_id, trade_date_ist AS stamp, trade_date_ist AS day, close, revision"
_INTRADAY = (
    "SELECT instrument_id, bar_start_utc AS stamp, "
    "(bar_start_utc AT TIME ZONE 'Asia/Kolkata')::date AS day, close, revision"
)
_TABLES = {
    "1d": (_DAILY, "price_bars_eod", "trade_date_ist"),
    "15m": (_INTRADAY, "price_bars_intraday_15m", "bar_start_utc"),
}


def run_quality_check(
    session_factory: sessionmaker[Session],
    instruments: InstrumentMasterPort,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
) -> str:
    """Write today's report for each approved feed, once a day after the deadline."""
    current = to_ist(now())
    if current.hour < DEADLINE_HOUR:
        return "too_early"
    with _only_one(session_factory, "data-quality") as acquired:
        if not acquired:
            return "already_running"
        with session_factory() as session:
            # One snapshot for the whole report, so a download running now cannot split it.
            session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            feeds = [feed for feed in _FEEDS if _is_approved(session, feed[0])]
            done = set(
                session.scalars(
                    select(QualityReportModel.source_id).where(
                        QualityReportModel.checked_on == current.date()
                    )
                )
            )
            due = [feed for feed in feeds if feed[0] not in done]
            if not due:
                return "nothing_due"
            active = [instrument_id for instrument_id, _ in _targets(session, instruments)]
            if not active:
                return "no_securities"
            # A trading day is due from 10:00 on the next day. Later days are left out entirely.
            due_until = (current - timedelta(hours=DEADLINE_HOUR)).date() - timedelta(days=1)
            _collect_days(session, feeds, active, due_until)
            for source_id, timeframe in due:
                _write_report(session, source_id, timeframe, len(active), current, due_until)
            session.commit()
    return "finished"


def _is_approved(session: Session, source_id: str) -> bool:
    try:
        _registry.require_approved(session, source_id)
    except DomainError as exc:
        _log.info("Feed %s is not checked: %s", source_id, exc.code)
        return False
    return True


def _collect_days(
    session: Session,
    feeds: Sequence[tuple[str, str]],
    active: Sequence[UUID],
    due_until: date,
) -> None:
    """Reduce the bars to one row per security and day, then work out the trading days."""
    session.execute(text("CREATE TEMP TABLE dq_active (instrument_id uuid) ON COMMIT DROP"))
    session.execute(text("INSERT INTO dq_active SELECT unnest(:ids)"), {"ids": list(active)})
    session.execute(
        text(
            "CREATE TEMP TABLE dq_days (timeframe text, instrument_id uuid, day date, "
            "bars int, corrected int, moves int) ON COMMIT DROP"
        )
    )
    for source_id, timeframe in feeds:
        columns, table, stamp = _TABLES[timeframe]
        # The names come from the fixed table above, never from input.
        statement = text(
            f"INSERT INTO dq_days WITH newest AS (SELECT DISTINCT ON (instrument_id, stamp) * "
            f"FROM ({columns} FROM {table} WHERE source_id = :source "
            f"AND instrument_id = ANY(:ids)) bars WHERE day <= :until "
            f"ORDER BY instrument_id, stamp, revision DESC), "
            f"compared AS (SELECT *, lag(close) OVER (PARTITION BY instrument_id ORDER BY stamp) "
            f"AS previous FROM newest) "
            f"SELECT :timeframe, instrument_id, day, count(*), "
            f"count(*) FILTER (WHERE revision > 1), "
            f"count(*) FILTER (WHERE abs(close - previous) > :large * previous) "
            f"FROM compared GROUP BY instrument_id, day"
        )
        for start in range(0, len(active), _BATCH):
            session.execute(
                statement,
                {
                    "source": source_id,
                    "timeframe": timeframe,
                    "ids": list(active[start : start + _BATCH]),
                    "large": LARGE_MOVE,
                    "until": due_until,
                },
            )
    session.execute(text("CREATE INDEX ON dq_days (timeframe, instrument_id, day)"))
    session.execute(text("ANALYZE dq_days"))
    session.execute(
        text(
            "CREATE TEMP TABLE dq_spans ON COMMIT DROP AS SELECT timeframe, instrument_id, "
            "min(day) AS first_day, max(day) AS last_day FROM dq_days GROUP BY 1, 2"
        )
    )
    # A day counts when at least half of the securities already being priced have a price, in
    # either feed. One feed failing therefore cannot hide a trading day from its own report.
    session.execute(
        text(
            "CREATE TEMP TABLE dq_calendar ON COMMIT DROP AS SELECT DISTINCT day FROM ("
            "SELECT d.day, count(*) AS priced, sum(count(*) FILTER (WHERE d.day = s.first_day)) "
            "OVER (PARTITION BY d.timeframe ORDER BY d.day) AS expected "
            "FROM dq_days d JOIN dq_spans s USING (timeframe, instrument_id) "
            "GROUP BY d.timeframe, d.day) counted WHERE 2 * priced >= expected"
        )
    )
    session.execute(text("ANALYZE dq_spans"))
    session.execute(text("ANALYZE dq_calendar"))


def _write_report(
    session: Session,
    source_id: str,
    timeframe: str,
    securities: int,
    current: datetime,
    due_until: date,
) -> None:
    latest: date | None = session.scalar(text("SELECT max(day) FROM dq_calendar"))
    report = QualityReportModel(
        report_id=uuid4(),
        source_id=source_id,
        timeframe=timeframe,
        checked_on=current.date(),
        created_at_utc=current.astimezone(UTC),
        latest_trading_day=latest,
        weekdays_since=_weekdays_between(latest, due_until) if latest else None,
        securities=securities,
        trading_days=session.scalar(text("SELECT count(*) FROM dq_calendar")) or 0,
        corrected_bars=session.scalar(
            text("SELECT coalesce(sum(corrected), 0) FROM dq_days WHERE timeframe = :timeframe"),
            {"timeframe": timeframe},
        )
        or 0,
        never_priced=0,
        out_of_date=0,
        missing_days=0,
        short_days=0,
        large_moves=0,
    )
    session.add(report)
    session.flush()

    values = {"report": report.report_id, "timeframe": timeframe, "latest": latest}
    insert = (
        "INSERT INTO data_quality_issues (report_id, instrument_id, kind, count, dates) SELECT "
        "CAST(:report AS uuid), "
    )
    session.execute(
        text(
            insert + "instrument_id, 'NEVER_PRICED', 1, CAST(ARRAY[] AS date[]) FROM dq_active a "
            "WHERE NOT EXISTS (SELECT 1 FROM dq_spans s WHERE s.timeframe = :timeframe "
            "AND s.instrument_id = a.instrument_id)"
        ),
        values,
    )
    # Look for the day itself: a stray price on a later non-trading day must not hide a miss.
    session.execute(
        text(
            insert + "s.instrument_id, 'OUT_OF_DATE', 1, ARRAY[s.last_day] FROM dq_spans s "
            "WHERE s.timeframe = :timeframe AND s.first_day <= CAST(:latest AS date) "
            "AND NOT EXISTS (SELECT 1 FROM dq_days d WHERE d.timeframe = s.timeframe "
            "AND d.instrument_id = s.instrument_id AND d.day = CAST(:latest AS date))"
        ),
        values,
    )
    session.execute(
        text(
            insert + "s.instrument_id, 'MISSING_DAYS', count(*), array_agg(c.day ORDER BY c.day "
            "DESC) FROM dq_spans s JOIN dq_calendar c ON c.day > s.first_day AND c.day < "
            "s.last_day WHERE s.timeframe = :timeframe AND NOT EXISTS (SELECT 1 FROM dq_days d "
            "WHERE d.timeframe = s.timeframe AND d.instrument_id = s.instrument_id "
            "AND d.day = c.day) GROUP BY s.instrument_id"
        ),
        values,
    )
    if timeframe == "15m":
        session.execute(
            text(
                insert + "instrument_id, 'SHORT_DAYS', count(*), array_agg(day ORDER BY day DESC) "
                "FROM dq_days JOIN dq_calendar USING (day) WHERE timeframe = :timeframe "
                "AND bars < :full GROUP BY instrument_id"
            ),
            {**values, "full": FULL_SESSION_BARS},
        )
    session.execute(
        text(
            insert + "instrument_id, 'LARGE_MOVES', sum(moves), array_agg(day ORDER BY day DESC) "
            "FROM dq_days WHERE timeframe = :timeframe AND moves > 0 GROUP BY instrument_id"
        ),
        values,
    )
    totals = dict(
        session.execute(
            select(QualityIssueModel.kind, func.sum(QualityIssueModel.count))
            .where(QualityIssueModel.report_id == report.report_id)
            .group_by(QualityIssueModel.kind)
        ).all()
    )
    for kind in QualityIssueKind:
        setattr(report, kind.value.lower(), int(totals.get(kind.value, 0)))
    old = select(QualityReportModel.report_id).where(
        QualityReportModel.source_id == source_id,
        QualityReportModel.checked_on <= current.date() - timedelta(days=KEEP_ISSUES_DAYS),
    )
    session.execute(delete(QualityIssueModel).where(QualityIssueModel.report_id.in_(old)))


def _weekdays_between(start: date, end: date) -> int:
    """Weekdays after `start` up to and including `end`."""
    days = (end - start).days
    return sum((start + timedelta(days=n)).weekday() < 5 for n in range(1, days + 1))


def latest_report(
    session: Session, source_id: str, *, viewer_user_id: UUID
) -> QualityReportContract:
    """Return the newest report. A report on a personal-use source has the same limits as it."""
    return _report_to_contract(_latest(session, source_id, viewer_user_id))


def list_issues(
    session: Session,
    source_id: str,
    *,
    viewer_user_id: UUID,
    kind: QualityIssueKind | None = None,
    limit: int = 50,
    offset: int = 0,
) -> QualityIssuePage:
    """List the newest report's findings, most affected securities first."""
    report = _latest(session, source_id, viewer_user_id)
    stmt = select(QualityIssueModel).where(QualityIssueModel.report_id == report.report_id)
    if kind is not None:
        stmt = stmt.where(QualityIssueModel.kind == kind.value)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(
            QualityIssueModel.count.desc(), QualityIssueModel.instrument_id, QualityIssueModel.kind
        )
        .limit(limit)
        .offset(offset)
    )
    return QualityIssuePage(
        report=_report_to_contract(report),
        items=tuple(
            QualityIssueContract(
                instrument_id=row.instrument_id,
                kind=QualityIssueKind(row.kind),
                count=row.count,
                dates=tuple(row.dates),
            )
            for row in rows
        ),
        total=total,
        limit=limit,
        offset=offset,
    )


def _latest(session: Session, source_id: str, viewer_user_id: UUID) -> QualityReportModel:
    require_viewer(session, source_id, viewer_user_id)
    report = session.scalar(
        select(QualityReportModel)
        .where(QualityReportModel.source_id == source_id)
        .order_by(QualityReportModel.checked_on.desc())
        .limit(1)
    )
    if report is None:
        raise NotFoundError(f"No data-quality report exists for {source_id!r} yet.")
    return report


def _report_to_contract(row: QualityReportModel) -> QualityReportContract:
    created = row.created_at_utc
    return QualityReportContract(
        source_id=row.source_id,
        timeframe=row.timeframe,
        checked_on=row.checked_on,
        created_at=created.replace(tzinfo=UTC) if created.tzinfo is None else ensure_utc(created),
        latest_trading_day=row.latest_trading_day,
        weekdays_since=row.weekdays_since,
        securities=row.securities,
        trading_days=row.trading_days,
        never_priced=row.never_priced,
        out_of_date=row.out_of_date,
        missing_days=row.missing_days,
        short_days=row.short_days,
        large_moves=row.large_moves,
        corrected_bars=row.corrected_bars,
    )
