"""Corporate actions, checks of the price scale, and the owner's answers (SIP-24 / C4).

Revision ID: 20270101_0010
Revises: 20261229_0009
Create Date: 2027-01-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20270101_0010"
down_revision: str | Sequence[str] | None = "20261229_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SOURCE = "upstox_corporate_actions"


def upgrade() -> None:
    op.create_table(
        "corporate_actions",
        sa.Column("action_id", sa.Uuid(), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("ex_date", sa.Date(), nullable=False),
        sa.Column("ratio", sa.String(length=32), nullable=True),
        sa.Column("factor_numerator", sa.BigInteger(), nullable=True),
        sa.Column("factor_denominator", sa.BigInteger(), nullable=True),
        sa.Column("amount", sa.Numeric(), nullable=True),
        sa.Column("record", sa.JSON(), nullable=True),
        sa.Column("record_sha256", sa.String(length=64), nullable=True),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("recorded_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "kind IN ('SPLIT', 'BONUS', 'DIVIDEND', 'RIGHTS', 'OTHER')",
            name="ck_corporate_actions_kind",
        ),
        sa.CheckConstraint(
            "(factor_numerator IS NULL) = (factor_denominator IS NULL)",
            name="ck_corporate_actions_factor_pair",
        ),
        sa.CheckConstraint(
            "factor_numerator IS NULL OR (kind IN ('SPLIT', 'BONUS') "
            "AND factor_numerator > 0 AND factor_denominator > 0)",
            name="ck_corporate_actions_factor",
        ),
        sa.CheckConstraint(
            "(owner_user_id IS NULL AND record_sha256 IS NOT NULL) OR (owner_user_id IS NOT NULL "
            "AND source_url IS NOT NULL AND reason IS NOT NULL AND factor_numerator IS NOT NULL)",
            name="ck_corporate_actions_origin",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("action_id"),
    )
    op.create_index(
        "ix_corporate_actions_instrument", "corporate_actions", ["instrument_id", "ex_date"]
    )
    op.create_table(
        "corporate_action_reads",
        sa.Column("read_id", sa.Uuid(), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("listed", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("read_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('SUCCEEDED', 'FAILED')",
            name="ck_corporate_action_reads_status",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("read_id"),
    )
    op.create_index(
        "ix_corporate_action_reads_instrument",
        "corporate_action_reads",
        ["instrument_id", "read_at_utc"],
    )
    op.create_table(
        "corporate_action_checks",
        sa.Column("check_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("ex_date", sa.Date(), nullable=False),
        sa.Column("factor_numerator", sa.BigInteger(), nullable=True),
        sa.Column("factor_denominator", sa.BigInteger(), nullable=True),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("formula_version", sa.String(length=32), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("checked_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "state IN ('ADJUSTED', 'NOT_ADJUSTED', 'UNCLEAR', 'NO_BARS')",
            name="ck_corporate_action_checks_state",
        ),
        sa.CheckConstraint(
            "method IN ('REWRITE', 'GAP', 'RECORD', 'OWNER')",
            name="ck_corporate_action_checks_method",
        ),
        sa.CheckConstraint(
            "method <> 'OWNER' OR (owner_user_id IS NOT NULL AND source_url IS NOT NULL "
            "AND reason IS NOT NULL)",
            name="ck_corporate_action_checks_owner",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("check_id"),
    )
    op.create_index(
        "ix_corporate_action_checks_series",
        "corporate_action_checks",
        ["instrument_id", "source_id", "ex_date"],
    )
    op.create_table(
        "history_refreshes",
        sa.Column("refresh_id", sa.Uuid(), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=16), nullable=False),
        sa.Column("requested_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("left_out_day", sa.Date(), nullable=True),
        sa.Column("finished_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "reason IN ('REWRITTEN', 'NEW_EVENT')",
            name="ck_history_refreshes_reason",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("refresh_id"),
    )
    op.create_index(
        "ix_history_refreshes_series",
        "history_refreshes",
        ["instrument_id", "source_id", "requested_at_utc"],
    )
    op.create_table(
        "price_breaks",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("previous_day", sa.Date(), nullable=False),
        sa.Column("ratio", sa.Numeric(), nullable=False),
        sa.Column("found_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["source_registry.source_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("instrument_id", "source_id", "day"),
    )
    op.create_table(
        "price_move_answers",
        sa.Column("answer_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("ratio", sa.Numeric(), nullable=False),
        sa.Column("is_real", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("answered_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instruments.instrument_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("answer_id"),
    )
    op.create_index(
        "ix_price_move_answers_instrument", "price_move_answers", ["instrument_id", "day"]
    )
    op.execute(
        sa.text(
            "INSERT INTO source_registry (source_id, provider_id, name, coverage, licence_type, "
            "permitted_use, freshness_tier, fields_allowed, rate_limits, retention_ttl_days, "
            "attribution_text, terms_url, terms_note, ai_use_allowed, approval_status, "
            "updated_at_utc) "
            "SELECT :source, provider_id, :name, :coverage, licence_type, permitted_use, "
            "'EOD', CAST(:fields AS JSON), rate_limits, retention_ttl_days, "
            "attribution_text, terms_url, :note, FALSE, 'PENDING', CURRENT_TIMESTAMP "
            "FROM source_registry WHERE source_id = 'upstox_eod'"
        ).bindparams(
            source=_SOURCE,
            name="Upstox corporate actions",
            coverage="Splits, bonuses, dividends and rights issues of about the last year.",
            fields='["name", "ex_date", "ratio", "amount", "details"]',
            note=(
                "Corporate actions page read on 2027-01-01: one security per request, recent "
                "events only. The same API usage policy and limits as the candle feeds apply."
            ),
        )
    )


def downgrade() -> None:
    for table in (
        "price_move_answers",
        "price_breaks",
        "history_refreshes",
        "corporate_action_checks",
        "corporate_action_reads",
        "corporate_actions",
    ):
        op.drop_table(table)
    op.execute(
        sa.text("DELETE FROM source_registry WHERE source_id = :source").bindparams(source=_SOURCE)
    )
