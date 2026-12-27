"""Instrument master identity and versioned attribute tables (SIP-21 / C1).

Revision ID: 20261228_0002
Revises: 20261207_0001
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261228_0002"
down_revision: str | Sequence[str] | None = "20261207_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OPEN = sa.text("valid_to IS NULL")
_OPEN_TRADEABLE = sa.text("valid_to IS NULL AND status <> 'DELISTED'")


def _create_version_table(name: str, *extra: sa.schema.SchemaItem) -> None:
    op.create_table(
        name,
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("source_timestamp_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at_utc", sa.DateTime(timezone=True), nullable=False),
        *extra,
        sa.CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name=f"ck_{name}_period"),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("version_id"),
    )
    op.create_index(f"ix_{name}_instrument_id", name, ["instrument_id"])


def _create_open_unique(name: str, table: str, columns: list[str], where: sa.TextClause) -> None:
    op.create_index(name, table, columns, unique=True, postgresql_where=where, sqlite_where=where)


def _forbid_overlapping_periods() -> None:
    """Reject overlapping history. btree_gist lets plain columns join a range exclusion."""
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    for name, table, columns, where in (
        ("ex_instrument_isins_instrument", "instrument_isins", ("instrument_id",), None),
        ("ex_instrument_isins_isin", "instrument_isins", ("isin",), None),
        ("ex_instrument_names_instrument", "instrument_names", ("instrument_id",), None),
        (
            "ex_instrument_listings_instrument",
            "instrument_listings",
            ("instrument_id", "exchange", "series"),
            None,
        ),
        (
            "ex_instrument_listings_symbol",
            "instrument_listings",
            ("exchange", "symbol", "series"),
            "status <> 'DELISTED'",
        ),
    ):
        op.create_exclude_constraint(
            name,
            table,
            *((sa.column(column), "=") for column in columns),
            (sa.func.daterange(sa.column("valid_from"), sa.column("valid_to")), "&&"),
            where=sa.text(where) if where else None,
            using="gist",
        )


def upgrade() -> None:
    op.create_table(
        "instruments",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("security_type", sa.String(length=32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "security_type IN ('EQUITY', 'ETF', 'INDEX', 'MUTUAL_FUND', 'REIT_INVIT')",
            name="ck_instruments_security_type",
        ),
        sa.PrimaryKeyConstraint("instrument_id"),
    )

    _create_version_table(
        "instrument_isins", sa.Column("isin", sa.String(length=12), nullable=False)
    )
    _create_open_unique("uq_instrument_isins_open_isin", "instrument_isins", ["isin"], _OPEN)
    _create_open_unique(
        "uq_instrument_isins_open_instrument", "instrument_isins", ["instrument_id"], _OPEN
    )

    _create_version_table(
        "instrument_names", sa.Column("name", sa.String(length=255), nullable=False)
    )
    _create_open_unique(
        "uq_instrument_names_open_instrument", "instrument_names", ["instrument_id"], _OPEN
    )

    _create_version_table(
        "instrument_listings",
        sa.Column("exchange", sa.String(length=32), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("series", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'DELISTED')", name="ck_instrument_listings_status"
        ),
    )
    _create_open_unique(
        "uq_instrument_listings_open_symbol",
        "instrument_listings",
        ["exchange", "symbol", "series"],
        _OPEN_TRADEABLE,
    )
    _create_open_unique(
        "uq_instrument_listings_open_instrument",
        "instrument_listings",
        ["instrument_id", "exchange", "series"],
        _OPEN,
    )
    op.create_index(
        "ix_instrument_listings_symbol", "instrument_listings", ["exchange", "symbol", "valid_from"]
    )
    op.create_table(
        "instrument_snapshots",
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("exchange", sa.String(length=32), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("source_timestamp_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("created", sa.Integer(), nullable=False),
        sa.Column("updated", sa.Integer(), nullable=False),
        sa.Column("unchanged", sa.Integer(), nullable=False),
        sa.Column("conflicts", sa.Integer(), nullable=False),
        sa.Column("missing", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id"),
    )
    op.create_index("ix_instrument_snapshots_as_of", "instrument_snapshots", ["as_of"])
    if op.get_bind().dialect.name == "postgresql":
        _forbid_overlapping_periods()


def downgrade() -> None:
    op.drop_table("instrument_snapshots")
    op.drop_table("instrument_listings")
    op.drop_table("instrument_names")
    op.drop_table("instrument_isins")
    op.drop_table("instruments")
