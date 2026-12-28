"""Security log of account events (SIP-63 / B5). It never holds passwords, tokens or emails."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.orm import Session

from sip_platform.domains.accounts_ops.contracts import (
    AuditEvent,
    AuditEventContract,
    AuditEventPage,
)
from sip_platform.domains.accounts_ops.models import AuditEventModel

RETENTION = timedelta(days=365)


def record(
    session: Session,
    event: AuditEvent,
    *,
    user_id: UUID | None,
    actor_user_id: UUID | None = None,
    roles_before: list[str] | None = None,
    roles_after: list[str] | None = None,
) -> None:
    """Add the entry to the caller's transaction, so it is saved together with the action."""
    session.add(
        AuditEventModel(
            event=event.value,
            user_id=user_id,
            actor_user_id=actor_user_id,
            roles_before=roles_before,
            roles_after=roles_after,
            occurred_at_utc=datetime.now(tz=UTC),
        )
    )


def list_events(
    session: Session,
    *,
    event: AuditEvent | None = None,
    user_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> AuditEventPage:
    """Newest first. The router allows administrators only."""
    stmt = select(AuditEventModel)
    if event is not None:
        stmt = stmt.where(AuditEventModel.event == event.value)
    if user_id is not None:
        stmt = stmt.where(AuditEventModel.user_id == user_id)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(AuditEventModel.occurred_at_utc.desc(), AuditEventModel.event_id)
        .limit(limit)
        .offset(offset)
    )
    return AuditEventPage(
        items=tuple(_to_contract(row) for row in rows), total=total, limit=limit, offset=offset
    )


def delete_expired(session: Session, now: datetime) -> int:
    """Delete entries older than the approved year and return how many there were."""
    result: CursorResult[Any] = session.execute(  # type: ignore[assignment]
        delete(AuditEventModel).where(AuditEventModel.occurred_at_utc < now - RETENTION)
    )
    session.commit()
    return result.rowcount


def _to_contract(row: AuditEventModel) -> AuditEventContract:
    at = row.occurred_at_utc
    return AuditEventContract(
        event_id=row.event_id,
        event=AuditEvent(row.event),
        user_id=row.user_id,
        actor_user_id=row.actor_user_id,
        roles_before=tuple(row.roles_before) if row.roles_before is not None else None,
        roles_after=tuple(row.roles_after) if row.roles_after is not None else None,
        occurred_at_utc=at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC),
    )
