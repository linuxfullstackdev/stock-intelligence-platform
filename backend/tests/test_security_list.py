"""Security-list tests (SIP-65 / C6). Every security is SYNTHETIC; nothing calls the network."""

import gzip
import json
import unittest
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.domains.accounts_ops.models import UserModel
from sip_platform.domains.instruments.contracts import SecurityType
from sip_platform.domains.instruments.isin import is_valid_isin
from sip_platform.domains.instruments.models import InstrumentListingModel, InstrumentModel
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data import jobs, providers, security_list
from sip_platform.domains.market_data.adapters import upstox_instruments
from sip_platform.domains.market_data.contracts import RunStatus, SecurityListRunContract
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.models import DataSourceModel, SecurityListRunModel
from sip_platform.domains.market_data.registry import SourceRegistryService
from tests.instrument_fixtures import build_session_factory
from tests.postgres_case import PostgresTestCase
from tests.source_fixtures import source_row

_DAY = datetime(2026, 3, 10, 2, 0, tzinfo=UTC)  # 07:30 IST on 10 March
_FIELDS = ["isin", "symbol", "name", "series"]


def make_isin(first_eleven: str) -> str:
    return next(first_eleven + d for d in "0123456789" if is_valid_isin(first_eleven + d))


SHARE = make_isin("INE000A0101")
SME = make_isin("INE000B0101")
ETF = make_isin("INF000C0101")
INVIT = make_isin("INE000D2301")
REIT = make_isin("INE000E2501")
BOND = make_isin("INE000F0701")


def item(symbol: str, isin: str | None, series: str = "EQ", **changes: object) -> dict[str, object]:
    return {
        "segment": "NSE_EQ",
        "name": f"SYNTHETIC {symbol}",
        "exchange": "NSE",
        "isin": isin,
        "instrument_type": series,
        "trading_symbol": symbol,
        "tick_size": 5.0,
        **changes,
    }


GOOD = [
    item("AAA", SHARE),
    item("BBB", SME, "SM"),
    item("CCC", ETF),
    item("DDD", INVIT, "IV"),
    item("EEE", REIT, "RR"),
]


class FileServer:
    """Serves the instruments file and records what was asked for."""

    def __init__(self, items: list[dict[str, object]]) -> None:
        self.items = items
        self.body: bytes | None = None
        self.modified: str | None = "Tue, 10 Mar 2026 00:35:00 GMT"  # 06:05 IST
        self.status = 200
        self.requests: list[httpx.Request] = []
        self.during_call: Callable[[], None] | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.during_call:
            self.during_call()
        body = (
            self.body if self.body is not None else gzip.compress(json.dumps(self.items).encode())
        )
        headers = {"Last-Modified": self.modified} if self.modified else {}
        return httpx.Response(self.status, content=body, headers=headers)


class LoadCase:
    """Shared helpers. Subclasses provide `factory` with an approved source."""

    factory: sessionmaker[Session]

    def prepare(self) -> None:
        providers._limiters.clear()
        self.server = FileServer(list(GOOD))
        self.client = httpx.Client(transport=httpx.MockTransport(self.server))
        self.addCleanup(self.client.close)  # type: ignore[attr-defined]

    def load(self, now: datetime = _DAY) -> SecurityListRunContract | None:
        return security_list.load_if_due(
            self.factory, InstrumentMasterService(), self.client, now=lambda: now
        )

    def loaded(self, now: datetime = _DAY) -> SecurityListRunContract:
        run = self.load(now)
        assert run is not None
        return run

    def count(self, model: type) -> int:
        with self.factory() as session:
            return session.scalar(select(func.count()).select_from(model)) or 0

    def next_day(self) -> datetime:
        self.server.modified = "Wed, 11 Mar 2026 00:35:00 GMT"
        return _DAY + timedelta(days=1)


class TestClassification(unittest.TestCase):
    """The series and the ISIN must agree. Anything else is left out."""

    def test_kinds(self) -> None:
        for series, isin, expected in (
            ("EQ", SHARE, SecurityType.EQUITY),
            ("BE", SHARE, SecurityType.EQUITY),
            ("SM", SME, SecurityType.EQUITY),
            ("EQ", ETF, SecurityType.ETF),
            ("IV", INVIT, SecurityType.REIT_INVIT),
            ("RR", REIT, SecurityType.REIT_INVIT),
            ("RR", INVIT, None),  # REIT series with an InvIT code.
            ("EQ", INVIT, None),
            ("EQ", BOND, None),
            ("N1", BOND, None),
            ("MF", ETF, None),  # Closed-end fund units, not an ETF.
            ("GB", "IN0020200054", None),
            ("", SHARE, None),
            ("EQ", "", None),
        ):
            with self.subTest(series=series, isin=isin):
                self.assertEqual(upstox_instruments.classify(series, isin), expected)


class TestSecurityList(LoadCase, unittest.TestCase):
    def setUp(self) -> None:
        self.factory = build_session_factory()
        self.owner_id = uuid4()
        with self.factory() as session:
            session.add(self._source(self.owner_id))
            session.commit()
        self.prepare()

    @staticmethod
    def _source(owner_id: UUID) -> DataSourceModel:
        return source_row(
            "upstox_instruments",
            fields_allowed=_FIELDS,
            approval_status="APPROVED",
            terms_checked_on=date(2026, 1, 5),
            approved_at_utc=_DAY,
            approved_by_user_id=owner_id,
        )

    def test_load_creates_each_kind_and_counts_what_it_skips(self) -> None:
        self.server.items += [
            item("FFF", BOND, "N1"),
            item("GGG", None),
            item("HHH", SHARE[:-1] + str((int(SHARE[-1]) + 1) % 10)),  # Wrong check digit.
            item("III", SHARE, name=" "),
            item("JJJFUT", None, "FUT", segment="NSE_FO"),
        ]
        run = self.loaded()
        self.assertEqual((run.status, run.created, run.skipped), (RunStatus.SUCCEEDED, 5, 4))
        self.assertEqual(run.details["skipped_by_series"], {"N1": 1, "INVALID": 3})
        self.assertEqual(run.as_of, date(2026, 3, 10))
        with self.factory() as session:
            page = InstrumentMasterService().search(session)
        self.assertEqual(
            [(x.symbol, x.security_type.value, x.is_synthetic) for x in page.items],
            [
                ("AAA", "EQUITY", False),
                ("BBB", "EQUITY", False),
                ("CCC", "ETF", False),
                ("DDD", "REIT_INVIT", False),
                ("EEE", "REIT_INVIT", False),
            ],
        )

    def test_the_file_is_asked_for_without_the_token(self) -> None:
        self.loaded()
        request = self.server.requests[0]
        self.assertEqual(request.url.host, "assets.upstox.com")
        self.assertNotIn("authorization", request.headers)

    def test_repeating_changes_nothing_and_a_rename_keeps_the_id(self) -> None:
        self.loaded()
        with self.factory() as session:
            before = InstrumentMasterService().resolve_by_symbol(session, "NSE", "AAA")
        now = self.next_day()
        self.server.items[0] = item("AAANEW", SHARE)
        run = self.loaded(now)
        self.assertEqual((run.created, run.updated, run.unchanged), (0, 1, 4))
        with self.factory() as session:
            after = InstrumentMasterService().resolve_by_symbol(session, "NSE", "AAANEW")
        assert before is not None and after is not None
        self.assertEqual(before.instrument_id, after.instrument_id)

    def test_missing_securities_are_reported_not_delisted(self) -> None:
        self.loaded()
        now = self.next_day()
        del self.server.items[0]
        run = self.loaded(now)
        self.assertEqual((run.missing, run.details["missing"][0]["symbol"]), (1, "AAA"))
        with self.factory() as session:
            statuses = set(session.scalars(select(InstrumentListingModel.status)))
        self.assertEqual(statuses, {"ACTIVE"})

    def test_conflicts_are_reported(self) -> None:
        self.server.items.append(item("AAA", make_isin("INE000G0101")))
        run = self.loaded()
        self.assertEqual((run.created, run.conflicts), (4, 2))
        self.assertEqual({x["reason"] for x in run.details["conflicts"]}, {"DUPLICATE_ROW"})

    def test_it_loads_once_a_day_after_seven_in_india(self) -> None:
        early = datetime(2026, 3, 10, 1, 0, tzinfo=UTC)  # 06:30 IST
        self.assertIsNotNone(self.load(early))  # The very first load does not wait.
        self.assertIsNotNone(self.load(_DAY))
        self.assertIsNone(self.load(_DAY + timedelta(hours=5)))
        self.next_day()
        self.assertIsNone(self.load(early + timedelta(days=1)))
        self.assertIsNotNone(self.load(_DAY + timedelta(days=1)))

    def test_bad_files_are_recorded_and_change_nothing(self) -> None:
        self.loaded()
        packed = gzip.compress(json.dumps(GOOD).encode())
        for day, (name, change) in enumerate(
            (
                ("cut short", {"body": packed[:-20]}),
                ("not json", {"body": b"<html>"}),
                ("not a list", {"body": b'{"segment": "NSE_EQ"}'}),
                ("odd entry", {"body": b"[1]"}),
                ("empty", {"body": b"[]"}),
                ("no date", {"modified": None}),
                ("future date", {"modified": "Fri, 10 Mar 2028 00:35:00 GMT"}),
                ("refused", {"status": 403}),
                ("older than the last one", {"modified": "Mon, 09 Mar 2026 00:35:00 GMT"}),
            ),
            start=1,
        ):
            with self.subTest(name):
                self.next_day()
                self.server.body, self.server.status = None, 200
                for key, value in change.items():
                    setattr(self.server, key, value)
                run = self.loaded(_DAY + timedelta(days=day))
                self.assertEqual(run.status, RunStatus.FAILED)
                self.assertEqual(self.count(InstrumentModel), 5)

    def test_oversized_file_is_refused(self) -> None:
        self.addCleanup(setattr, upstox_instruments, "_MAX_BYTES", upstox_instruments._MAX_BYTES)
        upstox_instruments._MAX_BYTES = 600
        plain = json.dumps(GOOD).encode()
        self.assertGreater(len(plain), 600)
        self.assertLess(len(gzip.compress(plain)), 600)
        for body in (plain, gzip.compress(plain)):
            self.server.body = body
            run = self.loaded()
            self.assertEqual((run.error_code, self.count(InstrumentModel)), ("provider_error", 0))

    def test_too_many_rows_are_refused(self) -> None:
        self.addCleanup(setattr, upstox_instruments, "_MAX_ROWS", 50_000)
        upstox_instruments._MAX_ROWS = 4
        self.assertEqual(self.loaded().error_code, "provider_error")

    def test_revocation_during_the_download_loads_nothing(self) -> None:
        def revoke() -> None:
            with self.factory() as session:
                SourceRegistryService().revoke(session, "upstox_instruments")

        self.server.during_call = revoke
        run = self.loaded()
        self.assertEqual((run.status, run.error_code), (RunStatus.FAILED, "source_not_approved"))
        self.assertEqual(self.count(InstrumentModel), 0)

    def test_a_file_with_only_conflicts_fails_and_still_reports_them(self) -> None:
        self.server.items = [item("AAA", SHARE), item("AAA", SME), item("BOND", BOND, "N1")]
        run = self.loaded()
        self.assertEqual((run.status, run.conflicts, run.skipped), (RunStatus.FAILED, 2, 1))
        self.assertEqual({x["reason"] for x in run.details["conflicts"]}, {"DUPLICATE_ROW"})

    def test_rows_without_a_segment_are_counted(self) -> None:
        broken = item("ZZZ", SHARE)
        del broken["segment"]
        odd = [item("YYY", SHARE, segment=7), item("XXX", SHARE, segment="")]
        self.server.body = json.dumps([*GOOD, broken, None, *odd]).encode()
        self.assertEqual(self.loaded().details["skipped_by_series"], {"INVALID": 4})

    def test_a_bare_false_is_not_mistaken_for_a_filtered_row(self) -> None:
        self.server.body = json.dumps([False, *GOOD]).encode()
        self.assertEqual(self.loaded().status, RunStatus.FAILED)

    def test_failures_are_retried_three_times_a_day(self) -> None:
        self.server.status = 500
        runs = [self.load() for _ in range(5)]
        self.assertEqual([run is not None for run in runs], [True, True, True, False, False])
        self.assertEqual(len(self.server.requests), 3)

    def test_revoked_source_is_not_called(self) -> None:
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_instruments")
        self.assertIsNone(self.load())
        self.assertEqual((self.server.requests, self.count(SecurityListRunModel)), ([], 0))

    def test_the_price_job_loads_the_list_first(self) -> None:
        settings = Settings(environment="test", price_ingestion_enabled=True)
        jobs.run_price_job(
            self.factory, InstrumentMasterService(), settings, self.client, now=lambda: _DAY
        )
        self.assertEqual(self.count(InstrumentModel), 5)

    def test_the_price_job_stops_when_the_list_is_refused_for_now(self) -> None:
        self.load()  # Securities are known, so only the refusal can stop the price feeds.
        self.server.requests.clear()
        self.server.status = 429
        settings = Settings(
            environment="test",
            price_ingestion_enabled=True,
            upstox_analytics_token=SecretStr("synthetic-token-never-real"),
        )
        with self.factory() as session:
            owner_id = session.get_one(DataSourceModel, "upstox_instruments").approved_by_user_id
            row = self._source(owner_id)  # type: ignore[arg-type]
            row.source_id = "upstox_eod"
            session.add(row)
            session.commit()
        result = jobs.run_price_job(
            self.factory, InstrumentMasterService(), settings, self.client, now=self.next_day
        )
        self.assertEqual(result, ("provider_busy", 0, 0))
        self.assertEqual(len(self.server.requests), 1)


class TestWhoMaySeeInstruments(unittest.TestCase):
    """Upstox's policy forbids showing its data to others, and the list is its data."""

    def setUp(self) -> None:
        self.factory = build_session_factory()
        with self.factory() as session:
            session.add(source_row("upstox_instruments", fields_allowed=_FIELDS))
            session.commit()
        settings = Settings(
            environment="test",
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
            allow_public_registration=True,
        )
        self.client = TestClient(create_app(settings=settings, session_factory=self.factory))
        self.owner = self._register("owner@example.com")  # The first user becomes admin.
        self.member = self._register("member@example.com")

    def _register(self, email: str) -> dict[str, str]:
        body = {"email": email, "display_name": "T", "password": "Correct-Horse-Battery-99"}
        made = self.client.post("/api/v1/accounts_ops/auth/register", json=body).json()
        return {"Authorization": f"Bearer {made['tokens']['access_token']}"}

    def _codes(self, path: str) -> tuple[int, int, int]:
        url = f"/api/v1{path}"
        return (
            self.client.get(url).status_code,
            self.client.get(url, headers=self.member).status_code,
            self.client.get(url, headers=self.owner).status_code,
        )

    def test_only_the_approver_sees_instruments_once_a_list_is_approved(self) -> None:
        self.assertEqual(self._codes("/instruments"), (401, 200, 200))
        today = datetime.now(tz=UTC).date() - timedelta(days=1)
        base = "/api/v1/market_data/sources/upstox_instruments"
        body = {"terms_checked_on": str(today), "confirms_terms_allow_use": True}
        self.client.post(f"{base}/approve", headers=self.owner, json=body).raise_for_status()
        some_id = uuid4()
        for path, owner_code in (
            ("/instruments", 200),
            ("/instruments/resolve?symbol=AAA", 404),
            (f"/instruments/{some_id}", 404),
            (f"/instruments/{some_id}/history", 404),
            ("/market_data/ingestion-runs/security-list", 200),
        ):
            with self.subTest(path):
                self.assertEqual(self._codes(path), (401, 403, owner_code))
        self.client.post(f"{base}/revoke", headers=self.owner).raise_for_status()
        self.assertEqual(self._codes("/instruments"), (401, 409, 409))


class TestSecurityListOnPostgres(LoadCase, PostgresTestCase):
    def test_seed_is_pending_and_a_load_is_stored(self) -> None:
        self.factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        self.prepare()
        self.assertIsNone(self.load())  # Seeded as PENDING.
        owner_id = uuid4()
        with self.factory() as session:
            source = session.get_one(DataSourceModel, "upstox_instruments")
            self.assertEqual(
                (source.approval_status, source.permitted_use, source.fields_allowed),
                ("PENDING", "PERSONAL_ONLY", _FIELDS),
            )
            session.add(
                UserModel(
                    user_id=owner_id,
                    email="list@example.com",
                    display_name="Owner",
                    password_hash="not-a-real-hash",
                    roles=["ADMIN"],
                )
            )
            session.flush()
            source.approval_status = "APPROVED"
            source.terms_checked_on = date(2026, 1, 5)
            source.approved_at_utc = _DAY
            source.approved_by_user_id = owner_id
            session.commit()
        self.assertEqual(self.loaded().created, 5)
        with self.factory() as session:
            found = session.scalar(
                text("SELECT details->>'skipped_by_series' FROM security_list_runs")
            )
        self.assertEqual(found, "{}")

        # From the final approval check until the commit, a revocation has to wait.
        with self.factory() as loading, self.factory() as revoking:
            SourceRegistryService().hold_approval(loading, "upstox_instruments")
            revoking.execute(text("SET LOCAL lock_timeout = '200ms'"))
            with self.assertRaises(OperationalError):
                SourceRegistryService().revoke(revoking, "upstox_instruments")
            revoking.rollback()
            loading.commit()
            SourceRegistryService().revoke(revoking, "upstox_instruments")
            with self.assertRaises(SourceNotApprovedError):
                SourceRegistryService().hold_approval(loading, "upstox_instruments")


if __name__ == "__main__":
    unittest.main()
