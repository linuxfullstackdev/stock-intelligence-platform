"""Source registry service and API tests (SIP-22 / C2)."""

import unittest
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import NotFoundError
from sip_platform.domains.accounts_ops.models import UserModel
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.models import DataSourceModel
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.timezones import to_ist
from tests.instrument_fixtures import build_session_factory
from tests.source_fixtures import source_row

_BASE = "/api/v1/market_data/sources"
_PASSWORD = "Correct-Horse-Battery-Staple-99"
_TODAY = to_ist(datetime.now(tz=UTC)).date()


class TestSourceRegistry(unittest.TestCase):
    """Only an admin who read the terms can approve, and only approved sources are usable."""

    def setUp(self) -> None:
        self.factory = build_session_factory()
        with self.factory() as session:
            session.add_all([source_row("upstox_eod"), source_row("synthetic_dev_fixture")])
            session.commit()
        settings = Settings(
            environment="test",
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
            allow_public_registration=True,
        )
        self.client = TestClient(create_app(settings=settings, session_factory=self.factory))
        self.admin = self._register("owner@example.com")  # The first user becomes admin.
        self.member = self._register("member@example.com")

    def _register(self, email: str) -> dict[str, str]:
        response = self.client.post(
            "/api/v1/accounts_ops/auth/register",
            json={"email": email, "display_name": "Test", "password": _PASSWORD},
        )
        return {"Authorization": f"Bearer {response.json()['tokens']['access_token']}"}

    def _approve(self, headers: dict[str, str], source_id: str = "upstox_eod", **body: object):  # type: ignore[no-untyped-def]
        payload = {"terms_checked_on": str(_TODAY), "confirms_terms_allow_use": True, **body}
        return self.client.post(f"{_BASE}/{source_id}/approve", headers=headers, json=payload)

    def test_reads_need_sign_in_and_show_licence_details(self) -> None:
        for path in ("", "/upstox_eod"):
            self.assertEqual(self.client.get(_BASE + path).status_code, 401)
        listed = self.client.get(_BASE, headers=self.member).json()
        self.assertEqual([x["source_id"] for x in listed], ["synthetic_dev_fixture", "upstox_eod"])
        found = self.client.get(f"{_BASE}/upstox_eod", headers=self.member).json()
        self.assertEqual(found["permitted_use"], "PERSONAL_ONLY")
        self.assertEqual(found["coverage"], "Test coverage")
        self.assertEqual(found["rate_limits"], [{"max_requests": 50, "per_seconds": 1}])
        self.assertEqual((found["approval_status"], found["ai_use_allowed"]), ("PENDING", False))
        missing = self.client.get(f"{_BASE}/unknown", headers=self.member)
        self.assertEqual(missing.status_code, 404)

    def test_only_an_admin_can_approve_or_revoke(self) -> None:
        for action in ("approve", "revoke"):
            url = f"{_BASE}/upstox_eod/{action}"
            body = {"terms_checked_on": str(_TODAY), "confirms_terms_allow_use": True}
            self.assertEqual(self.client.post(url, json=body).status_code, 401)
            self.assertEqual(self.client.post(url, json=body, headers=self.member).status_code, 403)
        with self.factory() as session:
            stored = session.get_one(DataSourceModel, "upstox_eod")
            self.assertEqual(stored.approval_status, "PENDING")

    def test_approval_records_who_when_and_which_terms(self) -> None:
        response = self._approve(self.admin)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["approval_status"], "APPROVED")
        self.assertEqual(response.json()["terms_checked_on"], str(_TODAY))
        self.assertTrue(response.json()["approved_at"].endswith("Z"))
        with self.factory() as session:
            admin_id = session.scalars(
                select(UserModel.user_id).where(UserModel.email == "owner@example.com")
            ).one()
            stored = session.get_one(DataSourceModel, "upstox_eod")
            self.assertEqual(stored.approved_by_user_id, admin_id)

    def test_approval_needs_a_real_terms_check(self) -> None:
        for body in (
            {"confirms_terms_allow_use": False},
            {"terms_checked_on": str(_TODAY + timedelta(days=1))},
            {"terms_checked_on": None},
            {"approved_by_user_id": "someone"},
        ):
            self.assertEqual(self._approve(self.admin, **body).status_code, 422, body)
        self.assertEqual(self._approve(self.admin, "unknown").status_code, 404)

    def test_require_approved_is_the_gate(self) -> None:
        service = SourceRegistryService()
        with self.factory() as session:
            for source_id, error in (
                ("upstox_eod", SourceNotApprovedError),
                ("unknown", NotFoundError),
            ):
                with self.assertRaises(error):
                    service.require_approved(session, source_id)
            self.assertEqual(
                service.require_approved(session, "synthetic_dev_fixture").provider_id, "synthetic"
            )
        self._approve(self.admin)
        with self.factory() as session:
            self.assertEqual(
                service.require_approved(session, "upstox_eod").source_id, "upstox_eod"
            )
        revoked = self.client.post(f"{_BASE}/upstox_eod/revoke", headers=self.admin)
        self.assertEqual(revoked.json()["approval_status"], "REVOKED")
        with self.factory() as session, self.assertRaises(SourceNotApprovedError):
            service.require_approved(session, "upstox_eod")

    def test_unconfirmed_use_cannot_be_approved(self) -> None:
        with self.factory() as session:
            session.add(source_row("nse_eod_files", permitted_use="UNCONFIRMED"))
            session.commit()
        response = self._approve(self.admin, "nse_eod_files")
        self.assertEqual(response.status_code, 409, response.text)
        found = self.client.get(f"{_BASE}/nse_eod_files", headers=self.member)
        self.assertEqual((found.status_code, found.json()["approval_status"]), (200, "PENDING"))
        revoked = self.client.post(f"{_BASE}/nse_eod_files/revoke", headers=self.admin)
        self.assertEqual(revoked.status_code, 200, revoked.text)

    def test_revoke_keeps_the_approval_evidence(self) -> None:
        self._approve(self.admin)
        found = self.client.post(f"{_BASE}/upstox_eod/revoke", headers=self.admin).json()
        self.assertEqual(found["terms_checked_on"], str(_TODAY))
        self.assertIsNotNone(found["approved_at"])


if __name__ == "__main__":
    unittest.main()
