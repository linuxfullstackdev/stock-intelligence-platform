"""Data-quality reports and findings (SIP-25 / C5).

Revision ID: 20261228_0006
Revises: 20261228_0005
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0006"
down_revision: str | Sequence[str] | None = "20261228_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COUNTS = (
    "securities",
    "trading_days",
    "never_priced",
    "out_of_date",
    "missing_days",
    "short_days",
    "large_moves",
    "corrected_bars",
)


def upgrade() -> None:
    op.create_table(
        "data_quality_reports",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("checked_on", sa.Date(), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("latest_trading_day", sa.Date(), nullable=True),
        sa.Column("weekdays_since", sa.Integer(), nullable=True),
        *(sa.Column(name, sa.Integer(), nullable=False) for name in _COUNTS),
        sa.CheckConstraint("timeframe IN ('1d', '15m')", name="ck_data_quality_reports_timeframe"),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("report_id"),
        sa.UniqueConstraint("source_id", "checked_on", name="uq_data_quality_reports_day"),
    )
    op.create_table(
        "data_quality_issues",
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("dates", sa.ARRAY(sa.Date()), nullable=False),
        sa.CheckConstraint(
            "kind IN ('NEVER_PRICED', 'OUT_OF_DATE', 'MISSING_DAYS', 'SHORT_DAYS', 'LARGE_MOVES')",
            name="ck_data_quality_issues_kind",
        ),
        sa.CheckConstraint("count > 0", name="ck_data_quality_issues_count"),
        sa.ForeignKeyConstraint(
            ["report_id"], ["data_quality_reports.report_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("report_id", "instrument_id", "kind"),
    )


def downgrade() -> None:
    op.drop_table("data_quality_issues")
    op.drop_table("data_quality_reports")
