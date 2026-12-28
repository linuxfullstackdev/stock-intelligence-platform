"""Load the provider's security list into the instrument master once a day (SIP-65 / C6)."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, time
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.exceptions import ConflictError, DomainError
from sip_platform.domains.instruments.contracts import InstrumentMasterPort, ReconciliationReport
from sip_platform.domains.market_data.contracts import (
    RunStatus,
    SecurityListRunContract,
)
from sip_platform.domains.market_data.models import DataSourceModel, SecurityListRunModel
from sip_platform.domains.market_data.prices import require_viewer
from sip_platform.domains.market_data.providers import SECURITY_LIST_SOURCE, open_upstox_instruments
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.timezones import IST_ZONE, ensure_utc, to_ist

_log = logging.getLogger(__name__)
_registry = SourceRegistryService()
READY_AFTER = time(7, 0)  # India time. Upstox refreshes the file at about 06:00.
MAX_FAILURES_PER_DAY = 3
MAX_DETAILS = 200  # Per kind. The counts are always complete.


def load_if_due(
    session_factory: sessionmaker[Session],
    instruments: InstrumentMasterPort,
    client: httpx.Client,
    *,
    now: Callable[[], datetime],
) -> SecurityListRunContract | None:
    """Load today's list unless it is done, too early, failing repeatedly or not approved.

    The caller must hold the price job's lock. A failure leaves the known securities usable.
    """
    started = now()
    with session_factory() as session:
        if not _is_due(session, started):
            return None
    try:
        adapter = open_upstox_instruments(session_factory, client, now=now)
    except DomainError as exc:
        _log.warning("Security list refused before it started: %s", exc.code)
        return None

    outcome: dict[str, Any] = _describe(None, {})
    try:
        found = adapter.fetch()
        outcome = _describe(None, found.skipped)
        with session_factory() as session:
            report = instruments.apply_snapshot(session, found.snapshot)
            outcome = _describe(report, found.skipped)
            if not (report.created or report.updated or report.unchanged):
                raise ConflictError("No row could be applied. The file may be out of date.")
            # A revocation since the download started must count, up to the commit.
            _registry.hold_approval(session, SECURITY_LIST_SOURCE)
            run = SecurityListRunModel(
                run_id=uuid4(),
                source_id=SECURITY_LIST_SOURCE,
                status=RunStatus.SUCCEEDED.value,
                as_of=found.snapshot.as_of,
                started_at_utc=started,
                finished_at_utc=now(),
                **outcome,
            )
            session.add(run)
            session.commit()
            return _to_contract(run)
    except DomainError as exc:
        code, message = exc.code, exc.message
    except Exception as exc:
        code, message = "unexpected_error", type(exc).__name__

    # Everything above was rolled back. Keep the conflicts, which can explain the failure.
    _log.warning("Security list failed: %s", code)
    failed = SecurityListRunModel(
        run_id=uuid4(),
        source_id=SECURITY_LIST_SOURCE,
        status=RunStatus.FAILED.value,
        started_at_utc=started,
        finished_at_utc=now(),
        error_code=code,
        error_message=message[:500],
        **{**outcome, "created": 0, "updated": 0, "unchanged": 0},
    )
    with session_factory() as session:
        session.add(failed)
        session.commit()
        return _to_contract(failed)


def _is_due(session: Session, current: datetime) -> bool:
    local = to_ist(current)
    since = {
        "today": datetime.combine(local.date(), time(0), IST_ZONE).astimezone(UTC),
        "ready": datetime.combine(local.date(), READY_AFTER, IST_ZONE).astimezone(UTC),
    }

    def count(status: RunStatus, after: datetime | None = None) -> int:
        stmt = (
            select(func.count())
            .select_from(SecurityListRunModel)
            .where(SecurityListRunModel.status == status.value)
        )
        if after is not None:
            stmt = stmt.where(SecurityListRunModel.started_at_utc >= after)
        return session.scalar(stmt) or 0

    if count(RunStatus.FAILED, since["today"]) >= MAX_FAILURES_PER_DAY:
        return False
    if local.time() < READY_AFTER:
        return count(RunStatus.SUCCEEDED) == 0  # Only the very first load does not wait.
    return count(RunStatus.SUCCEEDED, since["ready"]) == 0


def _describe(report: ReconciliationReport | None, skipped: dict[str, int]) -> dict[str, Any]:
    """Build the count and detail columns of a run."""
    conflicts = report.conflicts if report else ()
    missing = report.missing if report else ()
    return {
        "created": report.created if report else 0,
        "updated": report.updated if report else 0,
        "unchanged": report.unchanged if report else 0,
        "conflicts": len(conflicts),
        "missing": len(missing),
        "skipped": sum(skipped.values()),
        "details": {
            "skipped_by_series": skipped,
            "conflicts": [
                {"symbol": x.symbol, "series": x.series, "isin": x.isin, "reason": x.reason.value}
                for x in conflicts[:MAX_DETAILS]
            ],
            "missing": [
                {"symbol": x.symbol, "series": x.series, "isin": x.isin}
                for x in missing[:MAX_DETAILS]
            ],
        },
    }


def _to_contract(run: SecurityListRunModel) -> SecurityListRunContract:
    return SecurityListRunContract(
        run_id=run.run_id,
        source_id=run.source_id,
        status=RunStatus(run.status),
        as_of=run.as_of,
        created=run.created,
        updated=run.updated,
        unchanged=run.unchanged,
        conflicts=run.conflicts,
        missing=run.missing,
        skipped=run.skipped,
        details=run.details,
        error_code=run.error_code,
        error_message=run.error_message,
        started_at=_utc(run.started_at_utc),
        finished_at=_utc(run.finished_at_utc),
    )


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else ensure_utc(value)


def list_loads(
    session: Session, *, viewer_user_id: UUID, limit: int = 20
) -> tuple[SecurityListRunContract, ...]:
    """Newest first. Conflicts name securities, so the source's licence applies."""
    require_viewer(session, SECURITY_LIST_SOURCE, viewer_user_id)
    rows = session.scalars(
        select(SecurityListRunModel)
        .order_by(SecurityListRunModel.started_at_utc.desc(), SecurityListRunModel.run_id)
        .limit(limit)
    )
    return tuple(_to_contract(row) for row in rows)


def require_instrument_viewer(session: Session, viewer_user_id: UUID) -> None:
    """Once a personal-use list was ever approved, only its approver may read the instruments.

    Before that the instrument master cannot hold provider data, so any signed-in user may.
    """
    source = session.get(DataSourceModel, SECURITY_LIST_SOURCE)
    if source is not None and source.approved_by_user_id is not None:
        require_viewer(session, SECURITY_LIST_SOURCE, viewer_user_id)
