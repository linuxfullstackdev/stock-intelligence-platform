"""PostgreSQL migration tests for the source registry (SIP-22 / C2)."""

import unittest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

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
                ("upstox_eod", "EOD", "PENDING"),
                ("upstox_instruments", "EOD", "PENDING"),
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
                    [(50, 1), (500, 60), (2000, 1800)],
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


if __name__ == "__main__":
    unittest.main()
