"""Lookup, search, history and access tests for the instrument master (SIP-21 / C1)."""

import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import event

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import ConflictError
from sip_platform.domains.instruments.contracts import ListingStatus, SecurityType
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from sip_platform.domains.instruments.service import InstrumentMasterService
from tests.instrument_fixtures import (
    DAY_1,
    DAY_2,
    DAY_3,
    ISIN_A,
    ISIN_B,
    ISIN_C,
    build_session_factory,
    index_row,
    row,
    snapshot,
)

_BASE = "/api/v1/instruments"


class TestInstrumentsApi(unittest.TestCase):
    """AAA is renamed to NEW on day 2; BBB is delisted on day 2 and reused by C on day 3."""

    def setUp(self) -> None:
        self.factory = build_session_factory()
        with self.factory() as session:
            for snap in (
                snapshot(
                    DAY_1,
                    row("AAA", ISIN_A, name="Synthetic Alpha 100% Ltd"),
                    row("AAA", ISIN_A, name="Synthetic Alpha 100% Ltd", series="BL"),
                    row("BBB", ISIN_B, name="Synthetic Beta Ltd"),
                    index_row("SYN 50"),
                ),
                snapshot(
                    DAY_2,
                    row("NEW", ISIN_A, name="Synthetic Alpha 100% Ltd"),
                    row("NEW", ISIN_A, name="Synthetic Alpha 100% Ltd", series="BL"),
                    row("BBB", ISIN_B, name="Synthetic Beta Ltd", status=ListingStatus.DELISTED),
                ),
                snapshot(DAY_3, row("BBB", ISIN_C, name="Synthetic Gamma Ltd", series="BE")),
            ):
                self.assertEqual(reconcile_snapshot(session, snap).conflicts, ())
            session.commit()
        app = create_app(
            settings=Settings(
                environment="test",
                database_url="sqlite+pysqlite:///:memory:",
                jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
            ),
            session_factory=self.factory,
        )
        self.client = TestClient(app)
        registered = self.client.post(
            "/api/v1/accounts_ops/auth/register",
            json={
                "email": "owner@example.com",
                "display_name": "Owner",
                "password": "Correct-Horse-Battery-Staple-99",
            },
        )
        token = registered.json()["tokens"]["access_token"]
        self.client.headers["Authorization"] = f"Bearer {token}"

    def _resolve(self, **params: str) -> dict[str, object]:
        response = self.client.get(f"{_BASE}/resolve", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        payload: dict[str, object] = response.json()
        return payload

    def test_every_data_endpoint_requires_sign_in_but_status_is_public(self) -> None:
        del self.client.headers["Authorization"]
        for path in ("", "/resolve?symbol=NEW", f"/{uuid4()}", f"/{uuid4()}/history"):
            self.assertEqual(self.client.get(_BASE + path).status_code, 401, path)
        status = self.client.get(f"{_BASE}/status")
        self.assertEqual((status.status_code, status.json()["status"]), (200, "active"))

    def test_unconfigured_database_fails_closed(self) -> None:
        client = TestClient(create_app(settings=Settings(environment="test", database_url=None)))
        self.assertEqual(client.get(_BASE).status_code, 503)

    def test_resolve_current_symbol_prefers_eq_series_and_ignores_case(self) -> None:
        found = self._resolve(exchange="nse", symbol=" new ")
        self.assertEqual((found["isin"], found["series"]), (ISIN_A, "EQ"))
        self.assertEqual(self._resolve(symbol="NEW", series="bl")["series"], "BL")
        self.assertTrue(found["is_synthetic"])
        self.assertTrue(found["is_active"])

    def test_resolve_uses_the_date_it_is_given(self) -> None:
        old = self._resolve(symbol="AAA", as_of="2026-02-04")
        self.assertEqual(old["instrument_id"], self._resolve(symbol="NEW")["instrument_id"])
        self.assertEqual(self._resolve(symbol="NEW", as_of="2026-02-05")["symbol"], "NEW")
        for params in (
            {"symbol": "AAA", "as_of": "2026-02-05"},  # valid_to is exclusive
            {"symbol": "AAA", "as_of": "2026-01-04"},  # before the first record
            {"symbol": "AAA"},
            {"symbol": "BBB", "as_of": "2026-02-10"},  # delisted that day
            {"symbol": "NEW", "exchange": "BSE"},
        ):
            response = self.client.get(f"{_BASE}/resolve", params=params)
            self.assertEqual(response.status_code, 404, params)

    def test_reused_symbol_resolves_by_date(self) -> None:
        self.assertEqual(self._resolve(symbol="BBB", as_of="2026-01-10")["isin"], ISIN_B)
        self.assertEqual(self._resolve(symbol="BBB")["isin"], ISIN_C)

    def test_symbol_shared_by_two_instruments_needs_a_series(self) -> None:
        with self.factory() as session:
            snap = snapshot(DAY_3, row("NEW", "US0378331005", series="N1"))
            self.assertEqual(reconcile_snapshot(session, snap).created, 1)
            session.commit()
            with self.assertRaises(ConflictError):
                InstrumentMasterService().resolve_by_symbol(session, "NSE", "NEW")
        self.assertEqual(self.client.get(f"{_BASE}/resolve?symbol=NEW").status_code, 409)
        self.assertEqual(self._resolve(symbol="NEW", series="EQ")["isin"], ISIN_A)

    def test_get_by_id_and_unknown_or_malformed_id(self) -> None:
        instrument_id = self._resolve(symbol="NEW")["instrument_id"]
        found = self.client.get(f"{_BASE}/{instrument_id}").json()
        self.assertEqual((found["symbol"], found["series"]), ("NEW", "EQ"))
        self.assertEqual(self.client.get(f"{_BASE}/{uuid4()}").status_code, 404)
        self.assertEqual(self.client.get(f"{_BASE}/{uuid4()}/history").status_code, 404)
        self.assertEqual(self.client.get(f"{_BASE}/not-a-uuid").status_code, 422)

    def test_get_by_id_still_returns_a_delisted_instrument(self) -> None:
        old = self._resolve(symbol="BBB", as_of="2026-01-10")["instrument_id"]
        found = self.client.get(f"{_BASE}/{old}").json()
        self.assertEqual((found["status"], found["is_active"]), ("DELISTED", False))

    def test_history_is_ordered_and_carries_provenance(self) -> None:
        instrument_id = self._resolve(symbol="NEW", series="EQ")["instrument_id"]
        history = self.client.get(f"{_BASE}/{instrument_id}/history").json()
        self.assertEqual(
            [
                (x["symbol"], x["series"], x["valid_from"], x["valid_to"])
                for x in history["listings"]
            ],
            [
                ("AAA", "BL", "2026-01-05", "2026-02-05"),
                ("AAA", "EQ", "2026-01-05", "2026-02-05"),
                ("NEW", "BL", "2026-02-05", None),
                ("NEW", "EQ", "2026-02-05", None),
            ],
        )
        self.assertEqual([x["isin"] for x in history["isins"]], [ISIN_A])
        self.assertEqual(len(history["names"]), 1)
        self.assertEqual(history["listings"][0]["source_id"], "synthetic_dev_fixture")
        self.assertEqual(history["listings"][0]["source_timestamp"], "2026-01-05T12:30:00Z")

    def test_history_versions_are_read_in_one_statement(self) -> None:
        # Separate reads could mix the states before and after a concurrent reconciliation.
        statements: list[str] = []
        with self.factory() as session:
            found = InstrumentMasterService().resolve_by_symbol(session, "NSE", "NEW", series="EQ")
            assert found is not None
            engine = session.get_bind()

            def record(*args: object) -> None:
                statements.append(str(args[2]))

            event.listen(engine, "before_cursor_execute", record)
            history = InstrumentMasterService().get_history(session, found.instrument_id)
            event.remove(engine, "before_cursor_execute", record)
        tables = ("instrument_isins", "instrument_names", "instrument_listings")
        reads = [s for s in statements if any(table in s for table in tables)]
        self.assertEqual(len(reads), 1)
        self.assertEqual((len(history.isins), len(history.names), len(history.listings)), (1, 1, 4))

    def _search(self, **params: str | int | bool) -> list[tuple[str, str]]:
        response = self.client.get(_BASE, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return [(x["symbol"], x["series"]) for x in response.json()["items"]]

    def test_search_filters_and_order(self) -> None:
        self.assertEqual(
            self._search(), [("BBB", "BE"), ("NEW", "BL"), ("NEW", "EQ"), ("SYN 50", "")]
        )
        self.assertEqual(self._search(include_delisted=True)[:2], [("BBB", "BE"), ("BBB", "EQ")])
        self.assertEqual(self._search(q="gamma"), [("BBB", "BE")])
        self.assertEqual(self._search(q=ISIN_C.lower()), [("BBB", "BE")])
        self.assertEqual(self._search(security_type=SecurityType.INDEX.value), [("SYN 50", "")])
        self.assertEqual(self._search(exchange="BSE"), [])

    def test_search_treats_wildcards_as_text(self) -> None:
        self.assertEqual(self._search(q="100%"), [("NEW", "BL"), ("NEW", "EQ")])
        for text in ("%", "_"):
            expected = [("NEW", "BL"), ("NEW", "EQ")] if text == "%" else []
            self.assertEqual(self._search(q=text), expected)
        self.assertEqual(self._search(q="' OR 1=1 --"), [])
        self.assertEqual(self._search(q="\\"), [])
        with self.factory() as session:
            snap = snapshot(DAY_3, row("SLASH", "US0378331005", name="Synthetic A\\B Ltd"))
            self.assertEqual(reconcile_snapshot(session, snap).created, 1)
            session.commit()
        for text in ("\\", "a\\b"):
            self.assertEqual(self._search(q=text), [("SLASH", "EQ")])

    def test_search_paging_is_bounded(self) -> None:
        page = self.client.get(_BASE, params={"limit": 2, "offset": 1}).json()
        self.assertEqual([x["series"] for x in page["items"]], ["BL", "EQ"])
        self.assertEqual((page["total"], page["limit"], page["offset"]), (4, 2, 1))
        for bad in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"security_type": "CRYPTO"}):
            self.assertEqual(self.client.get(_BASE, params=bad).status_code, 422, bad)


if __name__ == "__main__":
    unittest.main()
