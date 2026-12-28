"""SQLAlchemy model for the data-source registry (SIP-22 / C2, ADR-004)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from sip_platform.core.database import Base


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


class DataSourceModel(Base):
    """Licence, limits and owner approval of one feed."""

    __tablename__ = "source_registry"
    __table_args__ = (
        CheckConstraint(
            "permitted_use IN ('PERSONAL_ONLY', 'COMMERCIAL', 'SYNTHETIC_DEV', 'UNCONFIRMED')",
            name="ck_source_registry_permitted_use",
        ),
        CheckConstraint(
            "freshness_tier IN ('EOD', 'DELAYED_15M', 'LIVE', 'SYNTHETIC')",
            name="ck_source_registry_freshness_tier",
        ),
        CheckConstraint(
            "approval_status IN ('PENDING', 'APPROVED', 'REVOKED')",
            name="ck_source_registry_approval_status",
        ),
        CheckConstraint(
            "(permitted_use = 'SYNTHETIC_DEV') = (freshness_tier = 'SYNTHETIC')",
            name="ck_source_registry_synthetic",
        ),
        CheckConstraint(
            "approval_status <> 'APPROVED' OR permitted_use = 'SYNTHETIC_DEV' OR "
            "(approved_by_user_id IS NOT NULL AND approved_at_utc IS NOT NULL "
            "AND terms_checked_on IS NOT NULL)",
            name="ck_source_registry_approval_evidence",
        ),
        CheckConstraint(
            "approval_status <> 'APPROVED' OR permitted_use <> 'UNCONFIRMED'",
            name="ck_source_registry_confirmed_use",
        ),
        CheckConstraint(
            "retention_ttl_days IS NULL OR retention_ttl_days > 0",
            name="ck_source_registry_retention",
        ),
    )

    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    licence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    permitted_use: Mapped[str] = mapped_column(String(32), nullable=False)
    freshness_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    coverage: Mapped[str] = mapped_column(Text, nullable=False)
    fields_allowed: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    rate_limits: Mapped[list[dict[str, int]]] = mapped_column(JSON, nullable=False)
    retention_ttl_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attribution_text: Mapped[str] = mapped_column(String(255), nullable=False)
    terms_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    terms_note: Mapped[str] = mapped_column(Text, nullable=False)
    ai_use_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    terms_checked_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    approved_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    approved_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )
