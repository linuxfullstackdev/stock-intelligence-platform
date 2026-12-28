"""Ingestion runs, raw responses and price hypertables (SIP-23 / C3, ADR-003).

Revision ID: 20261228_0004
Revises: 20261228_0003
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0004"
down_revision: str | Sequence[str] | None = "20261228_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create_bar_table(name: str, time_column: sa.Column[object], tier: str) -> None:
    op.create_table(
        name,
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        time_column,
        sa.Column("revision", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("freshness_tier", sa.String(length=32), nullable=False),
        sa.Column("open", sa.Numeric(), nullable=False),
        sa.Column("high", sa.Numeric(), nullable=False),
        sa.Column("low", sa.Numeric(), nullable=False),
        sa.Column("close", sa.Numeric(), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column("adjustment_basis", sa.String(length=32), nullable=False),
        sa.Column("source_timestamp_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(f"freshness_tier IN ('{tier}', 'SYNTHETIC')", name=f"ck_{name}_tier"),
        sa.CheckConstraint(
            "low > 0 AND high >= open AND high >= close AND low <= open AND low <= close",
            name=f"ck_{name}_ohlc",
        ),
        sa.CheckConstraint("volume >= 0", name=f"ck_{name}_volume"),
        sa.CheckConstraint("revision >= 1", name=f"ck_{name}_revision"),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["payload_id"], ["raw_price_payloads.payload_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("instrument_id", "source_id", time_column.name, "revision"),
    )


def _make_hypertable(name: str, time_column: str, chunk: str) -> None:
    """Partition by time and compress chunks older than 90 days (ADR-003)."""
    op.execute(
        f"SELECT create_hypertable('{name}', '{time_column}', "
        f"chunk_time_interval => INTERVAL '{chunk}', create_default_indexes => FALSE)"
    )
    op.execute(
        f"ALTER TABLE {name} SET (timescaledb.compress, "
        "timescaledb.compress_segmentby = 'instrument_id, source_id, freshness_tier', "
        f"timescaledb.compress_orderby = '{time_column} DESC, revision DESC')"
    )
    op.execute(f"SELECT add_compression_policy('{name}', INTERVAL '90 days')")


def upgrade() -> None:
    op.create_table(
        "ingestion_runs",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("from_date", sa.Date(), nullable=False),
        sa.Column("to_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("inserted", sa.Integer(), nullable=False),
        sa.Column("revised", sa.Integer(), nullable=False),
        sa.Column("unchanged", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("started_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("timeframe IN ('1d', '15m')", name="ck_ingestion_runs_timeframe"),
        sa.CheckConstraint(
            "status IN ('RUNNING', 'SUCCEEDED', 'FAILED')", name="ck_ingestion_runs_status"
        ),
        sa.CheckConstraint("from_date <= to_date", name="ck_ingestion_runs_dates"),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(
        "ix_ingestion_runs_key",
        "ingestion_runs",
        ["source_id", "instrument_id", "timeframe", "to_date"],
    )
    op.create_index("ix_ingestion_runs_started", "ingestion_runs", ["source_id", "started_at_utc"])
    op.create_table(
        "raw_price_payloads",
        sa.Column("payload_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("first_run_id", sa.Uuid(), nullable=False),
        sa.Column("request_path", sa.String(length=255), nullable=False),
        sa.Column("body_sha256", sa.String(length=64), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("fetched_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["first_run_id"], ["ingestion_runs.run_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("payload_id"),
        sa.UniqueConstraint(
            "source_id", "request_path", "body_sha256", name="uq_raw_price_payloads_content"
        ),
    )
    _create_bar_table(
        "price_bars_eod", sa.Column("trade_date_ist", sa.Date(), nullable=False), "EOD"
    )
    _create_bar_table(
        "price_bars_intraday_15m",
        sa.Column("bar_start_utc", sa.DateTime(timezone=True), nullable=False),
        "DELAYED_15M",
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
        _make_hypertable("price_bars_eod", "trade_date_ist", "1 year")
        _make_hypertable("price_bars_intraday_15m", "bar_start_utc", "1 month")


def downgrade() -> None:
    op.drop_table("price_bars_intraday_15m")
    op.drop_table("price_bars_eod")
    op.drop_table("raw_price_payloads")
    op.drop_table("ingestion_runs")
