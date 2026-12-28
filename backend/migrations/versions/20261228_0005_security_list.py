"""Security-list source and its load history (SIP-65 / C6).

Revision ID: 20261228_0005
Revises: 20261228_0004
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0005"
down_revision: str | Sequence[str] | None = "20261228_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SOURCE = "upstox_instruments"


def upgrade() -> None:
    op.create_table(
        "security_list_runs",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=True),
        sa.Column("created", sa.Integer(), nullable=False),
        sa.Column("updated", sa.Integer(), nullable=False),
        sa.Column("unchanged", sa.Integer(), nullable=False),
        sa.Column("conflicts", sa.Integer(), nullable=False),
        sa.Column("missing", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("started_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('SUCCEEDED', 'FAILED')", name="ck_security_list_status"),
        sa.CheckConstraint("status = 'FAILED' OR as_of IS NOT NULL", name="ck_security_list_as_of"),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index("ix_security_list_runs_started", "security_list_runs", ["started_at_utc"])
    # Same account terms and limits as the price feeds. File downloads have no published limit.
    op.execute(
        sa.text(
            "INSERT INTO source_registry (source_id, provider_id, name, coverage, licence_type, "
            "permitted_use, freshness_tier, fields_allowed, rate_limits, retention_ttl_days, "
            "attribution_text, terms_url, terms_note, ai_use_allowed, approval_status, "
            "updated_at_utc) "
            "SELECT :source, provider_id, :name, :coverage, licence_type, permitted_use, "
            "freshness_tier, CAST(:fields AS JSON), rate_limits, retention_ttl_days, "
            "attribution_text, terms_url, :note, FALSE, 'PENDING', CURRENT_TIMESTAMP "
            "FROM source_registry WHERE source_id = 'upstox_eod'"
        ).bindparams(
            source=_SOURCE,
            name="Upstox NSE security list",
            coverage="Current NSE shares, ETFs, REITs and InvITs. Leaves out delisted ones.",
            fields='["isin", "symbol", "name", "series"]',
            note=(
                "Instruments page read on 2026-12-28: daily file, refreshed at about 06:00 India "
                "time, without delisted stocks. No separate terms or limits are stated for it, so "
                "the API usage policy and standard API limits are applied."
            ),
        )
    )


def downgrade() -> None:
    op.drop_table("security_list_runs")
    op.execute(
        sa.text("DELETE FROM source_registry WHERE source_id = :source").bindparams(source=_SOURCE)
    )
