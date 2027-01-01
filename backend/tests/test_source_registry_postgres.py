"""PostgreSQL migration tests for the source registry (SIP-22 / C2)."""

import unittest
from datetime import UTC, date, datetime
from uuid import uuid4

from alembic import command
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from sip_platform.domains.accounts_ops.models import UserModel
from sip_platform.domains.market_data.models import DataSourceModel
from tests.postgres_case import PostgresTestCase
from tests.source_fixtures import source_row


class TestSourceRegistryMigration(PostgresTestCase):
    """Real sources start unapproved, and approval without evidence is impossible."""

    def test_seeds_leave_every_real_source_pending(self) -> None:
        rows = self.session.scalars(
            select(DataSourceModel).order_by(DataSourceModel.source_id)
        ).all()
        self.assertEqual(
            [(r.source_id, r.freshness_tier, r.approval_status) for r in rows],
            [
                ("nse_eod_files", "EOD", "PENDING"),
                ("synthetic_dev_fixture", "SYNTHETIC", "APPROVED"),
                ("upstox_15m", "DELAYED_15M", "PENDING"),
                ("upstox_corporate_actions", "EOD", "PENDING"),
                ("upstox_eod", "EOD", "PENDING"),
                ("upstox_instruments", "EOD", "PENDING"),
                ("upstox_latest", "DELAYED_15M", "PENDING"),
            ],
        )
        self.assertFalse(any(r.ai_use_allowed for r in rows))
        self.assertTrue(all(r.coverage for r in rows))
        for r in rows:
            if r.provider_id == "nse":
                self.assertEqual(r.permitted_use, "UNCONFIRMED")
            if r.provider_id == "upstox":
                self.assertEqual(r.permitted_use, "PERSONAL_ONLY")
                self.assertEqual(
                    [(x["max_requests"], x["per_seconds"]) for x in r.rate_limits],
                    [(1, 1), (500, 60), (2000, 1800)],
                )

    def test_constraints_reject_bad_rows(self) -> None:
        for constraint, overrides in (
            ("approval_evidence", {"approval_status": "APPROVED"}),
            ("approval_status", {"approval_status": "MAYBE"}),
            ("permitted_use", {"permitted_use": "ANY"}),
            ("freshness_tier", {"freshness_tier": "SOON"}),
            ("synthetic", {"freshness_tier": "SYNTHETIC"}),
            ("retention", {"retention_ttl_days": 0}),
        ):
            with (
                self.subTest(constraint),
                self.assertRaises(IntegrityError) as caught,
                self.session.begin_nested(),
            ):
                self.session.add(source_row("extra", **overrides))
                self.session.flush()
            self.assertIn(f"ck_source_registry_{constraint}", str(caught.exception))


class TestPaceMigration(PostgresTestCase):
    """Changing the request pace must not touch the owner's approval."""

    def test_approval_survives_and_downgrade_restores_the_limits(self) -> None:
        command.downgrade(self.config, "20261228_0007")
        user = UserModel(
            user_id=uuid4(), email="o@example.com", display_name="O", password_hash="x", roles=[]
        )
        self.session.add(user)
        self.session.flush()
        row = self.session.get_one(DataSourceModel, "upstox_eod")
        row.approval_status = "APPROVED"
        row.terms_checked_on = date(2026, 1, 5)
        row.approved_by_user_id = user.user_id
        row.approved_at_utc = datetime(2026, 1, 5, tzinfo=UTC)
        self.session.commit()

        for step, per_second in ((command.upgrade, 1), (command.downgrade, 50)):
            step(self.config, "20261229_0008" if per_second == 1 else "20261228_0007")
            self.session.expire_all()
            row = self.session.get_one(DataSourceModel, "upstox_eod")
            self.assertEqual(
                [(x["max_requests"], x["per_seconds"]) for x in row.rate_limits],
                [(per_second, 1), (500, 60), (2000, 1800)],
            )
            self.assertEqual(
                (row.approval_status, row.approved_by_user_id, row.terms_checked_on),
                ("APPROVED", user.user_id, date(2026, 1, 5)),
            )
            self.assertEqual(self.session.get_one(DataSourceModel, "nse_eod_files").rate_limits, [])
            self.session.rollback()


if __name__ == "__main__":
    unittest.main()
