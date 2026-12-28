"""Data-source registry service enforcing owner approval and licence metadata."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from sip_platform.core.exceptions import ConflictError, NotFoundError, ValidationError
from sip_platform.domains.market_data.contracts import (
    ApprovalStatus,
    DataSourceContract,
    PermittedUse,
    RateLimit,
    SourceApprovalRequest,
)
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.models import DataSourceModel
from sip_platform.shared_finance.provenance import FreshnessTier
from sip_platform.shared_finance.timezones import to_ist


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _to_contract(row: DataSourceModel) -> DataSourceContract:
    return DataSourceContract(
        source_id=row.source_id,
        provider_id=row.provider_id,
        name=row.name,
        licence_type=row.licence_type,
        permitted_use=PermittedUse(row.permitted_use),
        freshness_tier=FreshnessTier(row.freshness_tier),
        coverage=row.coverage,
        fields_allowed=tuple(row.fields_allowed),
        rate_limits=tuple(RateLimit(**limit) for limit in row.rate_limits),
        retention_ttl_days=row.retention_ttl_days,
        attribution_text=row.attribution_text,
        terms_url=row.terms_url,
        terms_note=row.terms_note,
        ai_use_allowed=row.ai_use_allowed,
        approval_status=ApprovalStatus(row.approval_status),
        terms_checked_on=row.terms_checked_on,
        approved_at=_to_utc(row.approved_at_utc),
    )


class SourceRegistryService:
    """Manage data-source licence records and owner approval state."""

    def list_sources(self, session: Session) -> tuple[DataSourceContract, ...]:
        """Return all registered sources ordered by source_id."""
        stmt = select(DataSourceModel).order_by(DataSourceModel.source_id)
        rows = session.scalars(stmt).all()
        return tuple(_to_contract(row) for row in rows)

    def get_source(self, session: Session, source_id: str) -> DataSourceContract:
        """Return one registered source or raise NotFoundError."""
        row = session.get(DataSourceModel, source_id)
        if row is None:
            raise NotFoundError(f"Data source {source_id!r} not found.")
        return _to_contract(row)

    def require_approved(self, session: Session, source_id: str) -> DataSourceContract:
        """Return the source if APPROVED, else raise NotFoundError or SourceNotApprovedError."""
        source = self.get_source(session, source_id)
        if source.approval_status != ApprovalStatus.APPROVED:
            raise SourceNotApprovedError(
                f"Data source {source_id!r} is {source.approval_status.value}, not APPROVED."
            )
        return source

    def hold_approval(self, session: Session, source_id: str) -> None:
        """Check approval and make a revocation wait until this transaction ends."""
        session.get(
            DataSourceModel, source_id, with_for_update={"read": True}, populate_existing=True
        )
        self.require_approved(session, source_id)

    def approve(
        self,
        session: Session,
        source_id: str,
        actor_user_id: UUID,
        request: SourceApprovalRequest,
    ) -> DataSourceContract:
        """Record owner approval for a data source."""
        today_ist = to_ist(datetime.now(tz=UTC)).date()
        if request.terms_checked_on > today_ist:
            raise ValidationError("terms_checked_on cannot be in the future (IST).")

        stmt = (
            select(DataSourceModel).where(DataSourceModel.source_id == source_id).with_for_update()
        )
        row = session.scalars(stmt).one_or_none()
        if row is None:
            raise NotFoundError(f"Data source {source_id!r} not found.")
        if PermittedUse(row.permitted_use) == PermittedUse.UNCONFIRMED:
            raise ConflictError(
                f"Data source {source_id!r} has UNCONFIRMED permitted_use; "
                "the permitted use must be recorded first."
            )

        row.approval_status = ApprovalStatus.APPROVED.value
        row.terms_checked_on = request.terms_checked_on
        row.approved_by_user_id = actor_user_id
        row.approved_at_utc = datetime.now(tz=UTC)
        session.commit()
        session.refresh(row)
        return _to_contract(row)

    def revoke(self, session: Session, source_id: str) -> DataSourceContract:
        """Revoke approval for a data source while preserving approval evidence."""
        stmt = (
            select(DataSourceModel).where(DataSourceModel.source_id == source_id).with_for_update()
        )
        row = session.scalars(stmt).one_or_none()
        if row is None:
            raise NotFoundError(f"Data source {source_id!r} not found.")

        row.approval_status = ApprovalStatus.REVOKED.value
        session.commit()
        session.refresh(row)
        return _to_contract(row)
