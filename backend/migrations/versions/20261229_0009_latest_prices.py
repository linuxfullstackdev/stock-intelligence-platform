"""Latest price of each security and the log of refreshes (SIP-66 / C7).

Revision ID: 20261229_0009
Revises: 20261229_0008
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261229_0009"
down_revision: str | Sequence[str] | None = "20261229_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SOURCE = "upstox_latest"


def upgrade() -> None:
    op.create_table(
        "latest_prices",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("freshness_tier", sa.String(length=32), nullable=False),
        sa.Column("last_price", sa.Numeric(), nullable=False),
        sa.Column("last_trade_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trade_date_ist", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(), nullable=True),
        sa.Column("high", sa.Numeric(), nullable=True),
        sa.Column("low", sa.Numeric(), nullable=True),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("fetched_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "freshness_tier IN ('DELAYED_15M', 'SYNTHETIC')", name="ck_latest_prices_tier"
        ),
        sa.CheckConstraint("last_price > 0", name="ck_latest_prices_last"),
        sa.CheckConstraint(
            "(open IS NULL AND high IS NULL AND low IS NULL AND volume IS NULL) OR "
            "(open IS NOT NULL AND high IS NOT NULL AND low IS NOT NULL AND volume IS NOT NULL "
            "AND low > 0 AND low <= open AND open <= high AND volume >= 0)",
            name="ck_latest_prices_day",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("instrument_id", "source_id"),
    )
    op.create_table(
        "latest_price_runs",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("priced", sa.Integer(), nullable=False),
        sa.Column("not_priced", sa.Integer(), nullable=False),
        sa.Column("rejected", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("started_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('SUCCEEDED', 'FAILED')", name="ck_latest_price_runs_status"),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index("ix_latest_price_runs_started", "latest_price_runs", ["started_at_utc"])
    op.execute(
        sa.text(
            "INSERT INTO source_registry (source_id, provider_id, name, coverage, licence_type, "
            "permitted_use, freshness_tier, fields_allowed, rate_limits, retention_ttl_days, "
            "attribution_text, terms_url, terms_note, ai_use_allowed, approval_status, "
            "updated_at_utc) "
            "SELECT :source, provider_id, :name, :coverage, licence_type, permitted_use, "
            "'DELAYED_15M', CAST(:fields AS JSON), rate_limits, retention_ttl_days, "
            "attribution_text, terms_url, :note, FALSE, 'PENDING', CURRENT_TIMESTAMP "
            "FROM source_registry WHERE source_id = 'upstox_eod'"
        ).bindparams(
            source=_SOURCE,
            name="Upstox latest prices",
            coverage="Latest price and day figures of current NSE securities, every 15 minutes.",
            fields='["last_price", "open", "high", "low", "volume"]',
            note=(
                "Full market quote page read on 2026-12-29: up to 500 securities per request. "
                "The same API usage policy and limits as the candle feeds apply."
            ),
        )
    )


def downgrade() -> None:
    op.drop_table("latest_price_runs")
    op.drop_table("latest_prices")
    op.execute(
        sa.text("DELETE FROM source_registry WHERE source_id = :source").bindparams(source=_SOURCE)
    )
