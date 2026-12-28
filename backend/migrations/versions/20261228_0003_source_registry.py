"""Data-source registry with licence metadata and owner approval (SIP-22 / C2).

Real sources are seeded as PENDING. Only an admin can approve one, after reading its terms.

Revision ID: 20261228_0003
Revises: 20261228_0002
Create Date: 2026-12-28
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0003"
down_revision: str | Sequence[str] | None = "20261228_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OHLCV = ["open", "high", "low", "close", "volume"]
_UPSTOX = {
    "provider_id": "upstox",
    "licence_type": "BROKER_API_TERMS",
    "permitted_use": "PERSONAL_ONLY",
    "fields_allowed": _OHLCV,
    # Published "Standard APIs" limits, read on 2026-12-28.
    "rate_limits": [
        {"max_requests": 50, "per_seconds": 1},
        {"max_requests": 500, "per_seconds": 60},
        {"max_requests": 2000, "per_seconds": 1800},
    ],
    "attribution_text": "Market data: Upstox API",
    "terms_url": "https://upstox.com/developer/api-documentation/api-usage-policy",
    "terms_note": (
        "Policy read on 2026-12-28: private storage and own analysis allowed with no retention "
        "limit; showing or passing data to others not allowed. Not stated: split and bonus "
        "adjustment, use with AI models, or any required attribution. The attribution text here "
        "is our own label."
    ),
    "approval_status": "PENDING",
}
_SEEDS = [
    {
        "source_id": "synthetic_dev_fixture",
        "provider_id": "synthetic",
        "name": "Synthetic development fixtures",
        "coverage": "Invented instruments only",
        "licence_type": "NONE",
        "permitted_use": "SYNTHETIC_DEV",
        "freshness_tier": "SYNTHETIC",
        "fields_allowed": _OHLCV,
        "rate_limits": [],
        "attribution_text": "Synthetic test fixture — not real NSE market data",
        "terms_url": None,
        "terms_note": "Invented data for development and tests.",
        "approval_status": "APPROVED",
    },
    {
        **_UPSTOX,
        "source_id": "upstox_eod",
        "name": "Upstox daily candles",
        "coverage": "NSE securities with an ISIN, from January 2000. Not indices or BSE.",
        "freshness_tier": "EOD",
    },
    {
        **_UPSTOX,
        "source_id": "upstox_15m",
        "name": "Upstox 15-minute candles (completed days)",
        "coverage": "NSE securities with an ISIN, from January 2022. Not indices or BSE.",
        "freshness_tier": "DELAYED_15M",
    },
    {
        "source_id": "nse_eod_files",
        "provider_id": "nse",
        "name": "NSE end-of-day files (optional)",
        "coverage": "Unconfirmed",
        "licence_type": "UNCONFIRMED",
        "permitted_use": "UNCONFIRMED",
        "freshness_tier": "EOD",
        "fields_allowed": [],
        "rate_limits": [],
        "attribution_text": "Market data: NSE",
        "terms_url": "https://www.nseindia.com/nse-terms-of-use",
        "terms_note": "Terms could not be read on 2026-12-28. No adapter exists.",
        "approval_status": "PENDING",
    },
]


def upgrade() -> None:
    table = op.create_table(
        "source_registry",
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("provider_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("licence_type", sa.String(length=64), nullable=False),
        sa.Column("permitted_use", sa.String(length=32), nullable=False),
        sa.Column("freshness_tier", sa.String(length=32), nullable=False),
        sa.Column("coverage", sa.Text(), nullable=False),
        sa.Column("fields_allowed", sa.JSON(), nullable=False),
        sa.Column("rate_limits", sa.JSON(), nullable=False),
        sa.Column("retention_ttl_days", sa.Integer(), nullable=True),
        sa.Column("attribution_text", sa.String(length=255), nullable=False),
        sa.Column("terms_url", sa.String(length=512), nullable=True),
        sa.Column("terms_note", sa.Text(), nullable=False),
        sa.Column("ai_use_allowed", sa.Boolean(), nullable=False),
        sa.Column("approval_status", sa.String(length=16), nullable=False),
        sa.Column("terms_checked_on", sa.Date(), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "permitted_use IN ('PERSONAL_ONLY', 'COMMERCIAL', 'SYNTHETIC_DEV', 'UNCONFIRMED')",
            name="ck_source_registry_permitted_use",
        ),
        sa.CheckConstraint(
            "freshness_tier IN ('EOD', 'DELAYED_15M', 'LIVE', 'SYNTHETIC')",
            name="ck_source_registry_freshness_tier",
        ),
        sa.CheckConstraint(
            "approval_status IN ('PENDING', 'APPROVED', 'REVOKED')",
            name="ck_source_registry_approval_status",
        ),
        sa.CheckConstraint(
            "(permitted_use = 'SYNTHETIC_DEV') = (freshness_tier = 'SYNTHETIC')",
            name="ck_source_registry_synthetic",
        ),
        sa.CheckConstraint(
            "approval_status <> 'APPROVED' OR permitted_use = 'SYNTHETIC_DEV' OR "
            "(approved_by_user_id IS NOT NULL AND approved_at_utc IS NOT NULL "
            "AND terms_checked_on IS NOT NULL)",
            name="ck_source_registry_approval_evidence",
        ),
        sa.CheckConstraint(
            "approval_status <> 'APPROVED' OR permitted_use <> 'UNCONFIRMED'",
            name="ck_source_registry_confirmed_use",
        ),
        sa.CheckConstraint(
            "retention_ttl_days IS NULL OR retention_ttl_days > 0",
            name="ck_source_registry_retention",
        ),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("source_id"),
    )
    now = datetime.now(tz=UTC)
    op.bulk_insert(
        table, [{**seed, "ai_use_allowed": False, "updated_at_utc": now} for seed in _SEEDS]
    )


def downgrade() -> None:
    op.drop_table("source_registry")
