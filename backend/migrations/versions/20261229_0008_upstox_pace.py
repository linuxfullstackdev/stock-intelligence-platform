"""Slow Upstox requests to one per second (SIP-23 / C3).

Upstox publishes 50 per second, but its firewall refused the connection for 10 minutes after 277
requests in 11 seconds (measured on 2026-12-29). The other published limits stay as they were.

Revision ID: 20261229_0008
Revises: 20261228_0007
Create Date: 2026-12-29
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261229_0008"
down_revision: str | Sequence[str] | None = "20261228_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _set_per_second(max_requests: int) -> None:
    limits = [
        {"max_requests": max_requests, "per_seconds": 1},
        {"max_requests": 500, "per_seconds": 60},
        {"max_requests": 2000, "per_seconds": 1800},
    ]
    op.execute(
        sa.text(
            "UPDATE source_registry SET rate_limits = CAST(:limits AS JSON), "
            "updated_at_utc = CURRENT_TIMESTAMP WHERE provider_id = 'upstox'"
        ).bindparams(limits=json.dumps(limits))
    )


def upgrade() -> None:
    _set_per_second(1)


def downgrade() -> None:
    _set_per_second(50)
