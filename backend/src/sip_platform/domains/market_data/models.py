"""SQLAlchemy models: source registry (SIP-22 / C2) and price ingestion (SIP-23 / C3)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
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


class IngestionRunModel(Base):
    """One attempt to fetch and store prices. Failed runs stay visible for follow-up."""

    __tablename__ = "ingestion_runs"
    __table_args__ = (
        CheckConstraint("timeframe IN ('1d', '15m')", name="ck_ingestion_runs_timeframe"),
        CheckConstraint(
            "status IN ('RUNNING', 'SUCCEEDED', 'FAILED')", name="ck_ingestion_runs_status"
        ),
        CheckConstraint("from_date <= to_date", name="ck_ingestion_runs_dates"),
        Index("ix_ingestion_runs_key", "source_id", "instrument_id", "timeframe", "to_date"),
        Index("ix_ingestion_runs_started", "source_id", "started_at_utc"),
    )

    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revised: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unchanged: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SecurityListRunModel(Base):
    """One finished load of the provider's security list, with what was not applied."""

    __tablename__ = "security_list_runs"
    __table_args__ = (
        CheckConstraint("status IN ('SUCCEEDED', 'FAILED')", name="ck_security_list_status"),
        CheckConstraint("status = 'FAILED' OR as_of IS NOT NULL", name="ck_security_list_as_of"),
        Index("ix_security_list_runs_started", "started_at_utc"),
    )

    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    as_of: Mapped[date | None] = mapped_column(Date, nullable=True)
    created: Mapped[int] = mapped_column(Integer, nullable=False)
    updated: Mapped[int] = mapped_column(Integer, nullable=False)
    unchanged: Mapped[int] = mapped_column(Integer, nullable=False)
    conflicts: Mapped[int] = mapped_column(Integer, nullable=False)
    missing: Mapped[int] = mapped_column(Integer, nullable=False)
    skipped: Mapped[int] = mapped_column(Integer, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RawPayloadModel(Base):
    """A provider response exactly as received. Rows are never updated."""

    __tablename__ = "raw_price_payloads"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "request_path", "body_sha256", name="uq_raw_price_payloads_content"
        ),
    )

    payload_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    first_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ingestion_runs.run_id", ondelete="RESTRICT"), nullable=False
    )
    request_path: Mapped[str] = mapped_column(String(255), nullable=False)
    body_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class _PriceBarColumns:
    """Columns shared by both price tables.

    Bars are append-only. A corrected value becomes a new `revision`; the highest is current.
    """

    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    freshness_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    # NUMERIC without a scale keeps exactly what the source sent.
    open: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    adjustment_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    source_timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("raw_price_payloads.payload_id", ondelete="RESTRICT"),
        nullable=False,
    )


def _bar_checks(table: str, tier: str) -> tuple[CheckConstraint, ...]:
    return (
        CheckConstraint(f"freshness_tier IN ('{tier}', 'SYNTHETIC')", name=f"ck_{table}_tier"),
        CheckConstraint(
            "low > 0 AND high >= open AND high >= close AND low <= open AND low <= close",
            name=f"ck_{table}_ohlc",
        ),
        CheckConstraint("volume >= 0", name=f"ck_{table}_volume"),
        CheckConstraint("revision >= 1", name=f"ck_{table}_revision"),
    )


class PriceBarEodModel(_PriceBarColumns, Base):
    """Daily bars. A TimescaleDB hypertable on PostgreSQL, one chunk per year."""

    __tablename__ = "price_bars_eod"
    __table_args__ = _bar_checks("price_bars_eod", "EOD")

    trade_date_ist: Mapped[date] = mapped_column(Date, primary_key=True)


class PriceBarIntraday15mModel(_PriceBarColumns, Base):
    """15-minute bars. A TimescaleDB hypertable on PostgreSQL, one chunk per month."""

    __tablename__ = "price_bars_intraday_15m"
    __table_args__ = _bar_checks("price_bars_intraday_15m", "DELAYED_15M")

    bar_start_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)


class LatestPriceModel(Base):
    """Newest price of each security. Replaced at every refresh, so no history is kept (C7)."""

    __tablename__ = "latest_prices"
    __table_args__ = (
        CheckConstraint(
            "freshness_tier IN ('DELAYED_15M', 'SYNTHETIC')", name="ck_latest_prices_tier"
        ),
        CheckConstraint("last_price > 0", name="ck_latest_prices_last"),
        CheckConstraint(
            "(open IS NULL AND high IS NULL AND low IS NULL AND volume IS NULL) OR "
            "(open IS NOT NULL AND high IS NOT NULL AND low IS NOT NULL AND volume IS NOT NULL "
            "AND low > 0 AND low <= open AND open <= high AND volume >= 0)",
            name="ck_latest_prices_day",
        ),
    )

    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), primary_key=True
    )
    freshness_tier: Mapped[str] = mapped_column(String(32), nullable=False)
    last_price: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    last_trade_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    trade_date_ist: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    high: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    low: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    fetched_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class LatestPriceRunModel(Base):
    """One refresh of the latest prices (C7)."""

    __tablename__ = "latest_price_runs"
    __table_args__ = (
        CheckConstraint("status IN ('SUCCEEDED', 'FAILED')", name="ck_latest_price_runs_status"),
        Index("ix_latest_price_runs_started", "started_at_utc"),
    )

    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    priced: Mapped[int] = mapped_column(Integer, nullable=False)
    not_priced: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected: Mapped[int] = mapped_column(Integer, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class QualityReportModel(Base):
    """Totals of one feed's data-quality check on one day (C5)."""

    __tablename__ = "data_quality_reports"
    __table_args__ = (
        UniqueConstraint("source_id", "checked_on", name="uq_data_quality_reports_day"),
        CheckConstraint("timeframe IN ('1d', '15m')", name="ck_data_quality_reports_timeframe"),
    )

    report_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    checked_on: Mapped[date] = mapped_column(Date, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    latest_trading_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    weekdays_since: Mapped[int | None] = mapped_column(Integer, nullable=True)
    securities: Mapped[int] = mapped_column(Integer, nullable=False)
    trading_days: Mapped[int] = mapped_column(Integer, nullable=False)
    never_priced: Mapped[int] = mapped_column(Integer, nullable=False)
    out_of_date: Mapped[int] = mapped_column(Integer, nullable=False)
    missing_days: Mapped[int] = mapped_column(Integer, nullable=False)
    short_days: Mapped[int] = mapped_column(Integer, nullable=False)
    large_moves: Mapped[int] = mapped_column(Integer, nullable=False)
    corrected_bars: Mapped[int] = mapped_column(Integer, nullable=False)


class QualityIssueModel(Base):
    """One kind of finding for one security in one report, with every date."""

    __tablename__ = "data_quality_issues"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('NEVER_PRICED', 'OUT_OF_DATE', 'MISSING_DAYS', 'SHORT_DAYS', 'LARGE_MOVES')",
            name="ck_data_quality_issues_kind",
        ),
        CheckConstraint("count > 0", name="ck_data_quality_issues_count"),
    )

    report_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("data_quality_reports.report_id", ondelete="CASCADE"),
        primary_key=True,
    )
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    dates: Mapped[list[date]] = mapped_column(
        ARRAY(Date).with_variant(JSON(), "sqlite"), nullable=False
    )


class CorporateActionModel(Base):
    """One event as recorded. A corrected record is a new row and the old one is withdrawn."""

    __tablename__ = "corporate_actions"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('SPLIT', 'BONUS', 'DIVIDEND', 'RIGHTS', 'OTHER')",
            name="ck_corporate_actions_kind",
        ),
        CheckConstraint(
            "(factor_numerator IS NULL) = (factor_denominator IS NULL)",
            name="ck_corporate_actions_factor_pair",
        ),
        CheckConstraint(
            "factor_numerator IS NULL OR (kind IN ('SPLIT', 'BONUS') "
            "AND factor_numerator > 0 AND factor_denominator > 0)",
            name="ck_corporate_actions_factor",
        ),
        CheckConstraint(
            "(owner_user_id IS NULL AND record_sha256 IS NOT NULL) OR (owner_user_id IS NOT NULL "
            "AND source_url IS NOT NULL AND reason IS NOT NULL AND factor_numerator IS NOT NULL)",
            name="ck_corporate_actions_origin",
        ),
        Index("ix_corporate_actions_instrument", "instrument_id", "ex_date"),
    )

    action_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    ratio: Mapped[str | None] = mapped_column(String(32), nullable=True)
    factor_numerator: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    factor_denominator: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)
    record: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    record_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    withdrawn_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CorporateActionReadModel(Base):
    """One request for a security's records. It shows which periods the records can cover."""

    __tablename__ = "corporate_action_reads"
    __table_args__ = (
        CheckConstraint(
            "status IN ('SUCCEEDED', 'FAILED')", name="ck_corporate_action_reads_status"
        ),
        Index("ix_corporate_action_reads_instrument", "instrument_id", "read_at_utc"),
    )

    read_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    listed: Mapped[int] = mapped_column(Integer, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    read_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CorporateActionCheckModel(Base):
    """One decision on whether a feed was already adjusted for an ex-date. The newest counts."""

    __tablename__ = "corporate_action_checks"
    __table_args__ = (
        CheckConstraint(
            "state IN ('ADJUSTED', 'NOT_ADJUSTED', 'UNCLEAR', 'NO_BARS')",
            name="ck_corporate_action_checks_state",
        ),
        CheckConstraint(
            "method IN ('REWRITE', 'GAP', 'RECORD', 'OWNER')",
            name="ck_corporate_action_checks_method",
        ),
        CheckConstraint(
            "method <> 'OWNER' OR (owner_user_id IS NOT NULL AND source_url IS NOT NULL "
            "AND reason IS NOT NULL)",
            name="ck_corporate_action_checks_owner",
        ),
        Index("ix_corporate_action_checks_series", "instrument_id", "source_id", "ex_date"),
    )

    # Ascending, so the newest of two checks made at the same moment is still known.
    check_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    factor_numerator: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    factor_denominator: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    formula_version: Mapped[str] = mapped_column(String(32), nullable=False)
    owner_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    checked_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class HistoryRefreshModel(Base):
    """A full new download asked for, because older prices may be on another scale."""

    __tablename__ = "history_refreshes"
    __table_args__ = (
        CheckConstraint("reason IN ('REWRITTEN', 'NEW_EVENT')", name="ck_history_refreshes_reason"),
        Index("ix_history_refreshes_series", "instrument_id", "source_id", "requested_at_utc"),
    )

    refresh_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("source_registry.source_id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(String(16), nullable=False)
    requested_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Newest day with a stored bar that the full download left out, so it kept its old scale.
    left_out_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    finished_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PriceBreakModel(Base):
    """Open jumps in daily prices, worked out again after each download."""

    __tablename__ = "price_breaks"

    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    source_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("source_registry.source_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    previous_day: Mapped[date] = mapped_column(Date, nullable=False)
    ratio: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    found_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PriceMoveAnswerModel(Base):
    """The owner's answers on jumps. All are kept; the newest counts."""

    __tablename__ = "price_move_answers"
    __table_args__ = (Index("ix_price_move_answers_instrument", "instrument_id", "day"),)

    answer_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    ratio: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    is_real: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    answered_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
