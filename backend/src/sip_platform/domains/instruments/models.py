"""SQLAlchemy models for stable instrument identity and versioned attributes (SIP-21 / C1).

`instruments` holds only what never changes. ISIN, name and listing are versioned rows valid
over [valid_from, valid_to); an open row has valid_to NULL. Partial unique indexes allow one
open value at a time and let an exchange reuse a symbol after a delisting. On PostgreSQL the
migration also adds exclusion constraints that forbid overlapping periods; SQLite has none.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from sip_platform.core.database import Base

_OPEN = text("valid_to IS NULL")
_OPEN_TRADEABLE = text("valid_to IS NULL AND status <> 'DELISTED'")


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


class InstrumentModel(Base):
    """Immutable internal identity of one security."""

    __tablename__ = "instruments"
    __table_args__ = (
        CheckConstraint(
            "security_type IN ('EQUITY', 'ETF', 'INDEX', 'MUTUAL_FUND', 'REIT_INVIT')",
            name="ck_instruments_security_type",
        ),
    )

    instrument_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    security_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class _VersionColumns:
    """Validity interval and provenance shared by all versioned tables."""

    version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class InstrumentIsinModel(_VersionColumns, Base):
    """ISIN history."""

    __tablename__ = "instrument_isins"
    __table_args__ = (
        CheckConstraint(
            "valid_to IS NULL OR valid_to > valid_from", name="ck_instrument_isins_period"
        ),
        Index(
            "uq_instrument_isins_open_isin",
            "isin",
            unique=True,
            postgresql_where=_OPEN,
            sqlite_where=_OPEN,
        ),
        Index(
            "uq_instrument_isins_open_instrument",
            "instrument_id",
            unique=True,
            postgresql_where=_OPEN,
            sqlite_where=_OPEN,
        ),
        Index("ix_instrument_isins_instrument_id", "instrument_id"),
    )

    isin: Mapped[str] = mapped_column(String(12), nullable=False)


class InstrumentNameModel(_VersionColumns, Base):
    """Name history."""

    __tablename__ = "instrument_names"
    __table_args__ = (
        CheckConstraint(
            "valid_to IS NULL OR valid_to > valid_from", name="ck_instrument_names_period"
        ),
        Index(
            "uq_instrument_names_open_instrument",
            "instrument_id",
            unique=True,
            postgresql_where=_OPEN,
            sqlite_where=_OPEN,
        ),
        Index("ix_instrument_names_instrument_id", "instrument_id"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)


class InstrumentListingModel(_VersionColumns, Base):
    """Exchange, symbol, series and trading-status history."""

    __tablename__ = "instrument_listings"
    __table_args__ = (
        CheckConstraint(
            "valid_to IS NULL OR valid_to > valid_from", name="ck_instrument_listings_period"
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'DELISTED')", name="ck_instrument_listings_status"
        ),
        Index(
            "uq_instrument_listings_open_symbol",
            "exchange",
            "symbol",
            "series",
            unique=True,
            postgresql_where=_OPEN_TRADEABLE,
            sqlite_where=_OPEN_TRADEABLE,
        ),
        Index(
            "uq_instrument_listings_open_instrument",
            "instrument_id",
            "exchange",
            "series",
            unique=True,
            postgresql_where=_OPEN,
            sqlite_where=_OPEN,
        ),
        Index("ix_instrument_listings_instrument_id", "instrument_id"),
        Index("ix_instrument_listings_symbol", "exchange", "symbol", "valid_from"),
    )

    exchange: Mapped[str] = mapped_column(String(32), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    series: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)


class InstrumentSnapshotModel(Base):
    """Evidence of one applied snapshot. The latest `as_of` decides which snapshots are stale."""

    __tablename__ = "instrument_snapshots"
    __table_args__ = (Index("ix_instrument_snapshots_as_of", "as_of"),)

    snapshot_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    exchange: Mapped[str] = mapped_column(String(32), nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created: Mapped[int] = mapped_column(Integer, nullable=False)
    updated: Mapped[int] = mapped_column(Integer, nullable=False)
    unchanged: Mapped[int] = mapped_column(Integer, nullable=False)
    conflicts: Mapped[int] = mapped_column(Integer, nullable=False)
    missing: Mapped[int] = mapped_column(Integer, nullable=False)
