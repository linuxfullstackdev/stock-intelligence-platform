"""Latest-price tests (SIP-66 / C7). All prices are SYNTHETIC; nothing calls the network."""

import json
import unittest
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import AuthorizationError
from sip_platform.domains.accounts_ops.models import UserModel
from sip_platform.domains.instruments.models import InstrumentModel
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data import jobs, latest_prices, providers
from sip_platform.domains.market_data.contracts import LatestPriceContract
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.models import (
    DataSourceModel,
    LatestPriceModel,
    LatestPriceRunModel,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.provenance import FreshnessTier
from sip_platform.workers.celery_app import INGESTION_QUEUE, LATEST_TASK, create_celery_app
from tests.instrument_fixtures import ISIN_A, ISIN_B, build_session_factory, row, snapshot
from tests.postgres_case import PostgresTestCase
from tests.source_fixtures import source_row

SETTINGS = Settings(
    environment="test",
    upstox_analytics_token=SecretStr("synthetic-token-never-real"),
    price_ingestion_enabled=True,
    price_backfill_days_eod=2,
    price_backfill_days_15m=2,
)


def ist(day: int, clock: str) -> datetime:
    """A moment in March 2026, given in India time. 10 March is a Tuesday."""
    return datetime.fromisoformat(f"2026-03-{day:02d}T{clock}:00+05:30").astimezone(UTC)


def quote(isin: str, traded: datetime, **changes: object) -> dict[str, object]:
    return {
        "instrument_token": f"NSE_EQ|{isin}",
        "last_price": 101.5,
        "last_trade_time": str(int(traded.timestamp() * 1000)),
        "volume": 1200,
        "ohlc": {"open": 100.1, "high": 102, "low": 99.95, "close": 101.5},
        **changes,
    }


class QuoteServer:
    """Answers quote requests, and candle requests with no candles."""

    def __init__(self) -> None:
        self.quotes: list[dict[str, object]] = []
        self.status = 200
        self.body: str | None = None
        self.asked: list[list[str]] = []
        self.candle_requests = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if "historical-candle" in request.url.path:
            self.candle_requests += 1
            return httpx.Response(200, json={"status": "success", "data": {"candles": []}})
        self.asked.append(request.url.params["instrument_key"].split(","))
        if self.status != 200:
            return httpx.Response(self.status, headers={"Retry-After": "600"})
        data = {f"NSE_EQ:{n}": item for n, item in enumerate(self.quotes)}
        body = self.body or json.dumps({"status": "success", "data": data})
        return httpx.Response(200, text=body)


class LatestCase(unittest.TestCase):
    def setUp(self) -> None:
        providers._limiters.clear()
        self.addCleanup(providers._limiters.clear)
        self.factory: sessionmaker[Session] = build_session_factory()
        self.owner_id = uuid4()
        with self.factory() as session:
            for source_id, tier in (
                ("upstox_latest", "DELAYED_15M"),
                ("upstox_eod", "EOD"),
                ("upstox_15m", "DELAYED_15M"),
            ):
                session.add(
                    source_row(
                        source_id,
                        freshness_tier=tier,
                        fields_allowed=["last_price", "open", "high", "low", "close", "volume"],
                        approval_status="APPROVED",
                        terms_checked_on=date(2026, 1, 5),
                        approved_at_utc=ist(1, "10:00"),
                        approved_by_user_id=self.owner_id,
                    )
                )
            reconcile_snapshot(
                session,
                snapshot(
                    date(2026, 1, 5),
                    row("AAA", ISIN_A),
                    row("BBB", ISIN_B),
                    tier=FreshnessTier.EOD,
                ),
            )
            session.commit()
            page = InstrumentMasterService().search(session, limit=10)
            self.ids = {item.isin: item.instrument_id for item in page.items}
        self.server = QuoteServer()
        self.client = httpx.Client(transport=httpx.MockTransport(self.server))
        self.addCleanup(self.client.close)

    def refresh(self, at: datetime) -> str:
        return jobs.run_latest_price_job(
            self.factory, InstrumentMasterService(), SETTINGS, self.client, now=lambda: at
        )

    def read(self, at: datetime, viewer: UUID | None = None) -> dict[str, LatestPriceContract]:
        with self.factory() as session:
            found = latest_prices.read_latest(
                session,
                list(self.ids.values()),
                viewer_user_id=viewer or self.owner_id,
                current=at,
            )
        names = {instrument_id: isin for isin, instrument_id in self.ids.items()}
        return {str(names[item.instrument_id]): item for item in found}

    def runs(self) -> list[LatestPriceRunModel]:
        with self.factory() as session:
            return list(
                session.scalars(
                    select(LatestPriceRunModel).order_by(LatestPriceRunModel.started_at_utc)
                )
            )


class TestRefresh(LatestCase):
    def test_prices_are_exact_and_traceable(self) -> None:
        now = ist(10, "11:30")
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"))]
        self.assertEqual(self.refresh(now), "refreshed")
        self.assertEqual(
            sorted(self.server.asked[0]), sorted([f"NSE_EQ|{ISIN_A}", f"NSE_EQ|{ISIN_B}"])
        )
        found = self.read(now)
        self.assertEqual(list(found), [ISIN_A])  # BBB was not sent, so it is left out.
        item = found[ISIN_A]
        self.assertEqual(
            (item.last_price, item.open, item.high, item.low, item.volume),
            (Decimal("101.5"), Decimal("100.1"), Decimal("102"), Decimal("99.95"), 1200),
        )
        self.assertEqual((item.trade_date, item.is_old), (date(2026, 3, 10), False))
        self.assertTrue(item.day_unfinished)
        stamp = item.provenance
        self.assertEqual(
            (stamp.source_id, stamp.freshness_tier, stamp.source_timestamp),
            ("upstox_latest", FreshnessTier.DELAYED_15M, ist(10, "11:29")),
        )
        self.assertEqual(stamp.ingestion_timestamp, now)
        (run,) = self.runs()
        self.assertEqual((run.status, run.priced, run.not_priced), ("SUCCEEDED", 1, 1))

    def test_a_security_that_has_not_traded_today_shows_no_day_figures(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(9, "15:20"), volume=0)]
        self.refresh(ist(10, "11:30"))
        item = self.read(ist(10, "11:30"))[ISIN_A]
        self.assertEqual((item.last_price, item.trade_date), (Decimal("101.5"), date(2026, 3, 9)))
        self.assertEqual((item.open, item.high, item.low, item.volume), (None,) * 4)
        self.assertFalse(item.day_unfinished)

    def test_bad_quotes_are_counted_and_do_not_hide_good_ones(self) -> None:
        now, traded = ist(10, "11:30"), ist(10, "11:29")
        good = quote(ISIN_B, traded)
        day = {"open": 100, "high": 102, "low": 99, "close": 101}
        for name, bad in {
            "zero price": quote(ISIN_A, traded, last_price=0),
            "text price": quote(ISIN_A, traded, last_price="101"),
            "no day": quote(ISIN_A, traded, ohlc=None),
            "open above high": quote(ISIN_A, traded, ohlc={**day, "open": 103}),
            "zero low": quote(ISIN_A, traded, ohlc={**day, "low": 0}),
            "part volume": quote(ISIN_A, traded, volume=1.5),
            "negative volume": quote(ISIN_A, traded, volume=-1),
            "future trade": quote(ISIN_A, now + timedelta(minutes=5)),
            "no time": quote(ISIN_A, traded, last_trade_time=None),
            "huge time": quote(ISIN_A, traded, last_trade_time="9" * 30),
        }.items():
            with self.subTest(name):
                with self.factory() as session:
                    session.query(LatestPriceRunModel).delete()
                    session.commit()
                self.server.quotes = [bad, good]
                self.assertEqual(self.refresh(now), "refreshed")
                self.assertEqual(list(self.read(now)), [ISIN_B])
                self.assertEqual((self.runs()[0].priced, self.runs()[0].rejected), (1, 1))

    def test_never_traded_is_not_an_error(self) -> None:
        self.server.quotes = [quote(ISIN_A, datetime(1980, 1, 1, tzinfo=UTC), last_price=0)]
        self.refresh(ist(10, "11:30"))
        (run,) = self.runs()
        self.assertEqual((run.priced, run.not_priced, run.rejected), (0, 2, 0))

    def test_last_price_may_run_ahead_of_the_high(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"), last_price=102.05)]
        self.refresh(ist(10, "11:30"))
        self.assertEqual(self.read(ist(10, "11:30"))[ISIN_A].last_price, Decimal("102.05"))

    def test_only_the_newest_price_is_kept(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29")), quote(ISIN_B, ist(10, "11:29"))]
        self.refresh(ist(10, "11:30"))
        self.server.quotes = [quote(ISIN_A, ist(10, "11:44"), last_price=101.9)]
        self.refresh(ist(10, "11:45"))
        found = self.read(ist(10, "11:45"))
        self.assertEqual(found[ISIN_A].last_price, Decimal("101.9"))
        # BBB got no new quote: its older price stays, with its own time.
        self.assertEqual(found[ISIN_B].provenance.ingestion_timestamp, ist(10, "11:30"))

    def test_once_per_quarter_hour_in_market_hours(self) -> None:
        for clock, expected in (
            ("09:14", "not_due"),
            ("09:15", "refreshed"),
            ("09:29", "not_due"),
            ("09:30", "refreshed"),
            ("15:31", "refreshed"),
            ("15:45", "refreshed"),  # The day's final figures.
            ("16:00", "not_due"),
            ("23:59", "not_due"),
        ):
            with self.subTest(clock):
                self.assertEqual(self.refresh(ist(10, clock)), expected)
        # A computer that was off at the close still gets the final figures in the evening.
        self.assertEqual(self.refresh(ist(11, "20:00")), "refreshed")
        self.assertEqual(self.refresh(ist(11, "20:15")), "not_due")

    def test_a_failure_keeps_the_old_prices_and_waits_five_minutes(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"))]
        self.refresh(ist(10, "11:30"))
        self.server.body = "not json"
        self.assertEqual(self.refresh(ist(10, "11:45")), "provider_error")
        self.assertEqual(self.refresh(ist(10, "11:49")), "not_due")
        self.server.body = None
        self.assertEqual(self.refresh(ist(10, "11:50")), "refreshed")
        self.assertEqual([run.status for run in self.runs()], ["SUCCEEDED", "FAILED", "SUCCEEDED"])
        self.assertNotIn("synthetic-token", str([run.error_message for run in self.runs()]))

    def test_500_securities_per_request(self) -> None:
        targets = [(uuid4(), f"INE{n:06d}010") for n in range(501)]
        latest_prices.refresh_if_due(
            self.factory, lambda: targets, SETTINGS, self.client, now=lambda: ist(10, "11:30")
        )
        self.assertEqual([len(asked) for asked in self.server.asked], [500, 1])

    def test_a_failure_after_the_first_request_changes_nothing(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"))]
        self.refresh(ist(10, "11:30"))
        targets = [(self.ids[ISIN_A], ISIN_A), *((uuid4(), f"INE{n:06d}010") for n in range(500))]
        good = json.dumps(
            {
                "status": "success",
                "data": {"a": quote(ISIN_A, ist(10, "11:44"), last_price=101.9)},
            }
        )
        replies = [good, "not json"]
        client = httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, text=replies.pop(0)))
        )
        self.addCleanup(client.close)
        result = latest_prices.refresh_if_due(
            self.factory, lambda: targets, SETTINGS, client, now=lambda: ist(10, "11:45")
        )
        self.assertEqual((result, replies), ("provider_error", []))
        self.assertEqual(self.read(ist(10, "11:45"))[ISIN_A].last_price, Decimal("101.5"))

    def test_nothing_is_asked_without_approval_or_when_switched_off(self) -> None:
        off = SETTINGS.model_copy(update={"price_ingestion_enabled": False})
        service = InstrumentMasterService()
        self.assertEqual(
            jobs.run_latest_price_job(self.factory, service, off, self.client), "disabled"
        )
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_latest")
        self.assertEqual(self.refresh(ist(10, "11:30")), "not_due")
        self.assertEqual((self.server.asked, self.runs()), ([], []))

    def test_revocation_during_the_request_stores_nothing(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"))]
        original = self.server.__call__

        def revoke_first(request: httpx.Request) -> httpx.Response:
            with self.factory() as session:
                SourceRegistryService().revoke(session, "upstox_latest")
            return original(request)

        client = httpx.Client(transport=httpx.MockTransport(revoke_first))
        self.addCleanup(client.close)
        result = jobs.run_latest_price_job(
            self.factory,
            InstrumentMasterService(),
            SETTINGS,
            client,
            now=lambda: ist(10, "11:30"),
        )
        self.assertEqual(result, "source_not_approved")
        with self.factory() as session:
            self.assertEqual(session.scalars(select(LatestPriceModel)).all(), [])


class TestSharingWithTheHistoryJob(LatestCase):
    def history(self, at: datetime) -> jobs.JobSummary:
        return jobs.run_price_job(
            self.factory, InstrumentMasterService(), SETTINGS, self.client, now=lambda: at
        )

    def test_the_history_job_refreshes_once_and_carries_on(self) -> None:
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"))]
        # Two securities, daily and 15-minute prices: four downloads around one refresh.
        self.assertEqual(self.history(ist(10, "11:30")), ("finished", 4, 0))
        self.assertEqual((len(self.server.asked), self.server.candle_requests), (1, 4))

    def test_a_block_stops_the_history_job_too(self) -> None:
        self.server.status = 429
        self.assertEqual(self.history(ist(10, "11:30")), ("provider_busy", 0, 0))
        self.assertEqual((len(self.server.asked), self.server.candle_requests), (1, 0))

    def test_another_failure_does_not_stop_it(self) -> None:
        self.server.body = "not json"
        self.assertEqual(self.history(ist(10, "11:30")), ("finished", 4, 0))


class TestIsOld(unittest.TestCase):
    """More than 30 minutes of market time without an update. Worked out by hand."""

    def test_cases(self) -> None:
        for name, fetched, current, expected in (
            ("30 minutes exactly", ist(10, "11:00"), ist(10, "11:30"), False),
            ("31 minutes", ist(10, "10:59"), ist(10, "11:30"), True),
            ("evening, final figures", ist(10, "15:45"), ist(10, "22:00"), False),
            ("evening, missed the close", ist(10, "14:59"), ist(10, "22:00"), True),
            ("next morning before opening", ist(10, "15:45"), ist(11, "08:00"), False),
            ("first half hour of the day", ist(10, "15:45"), ist(11, "09:44"), False),
            ("after the first half hour", ist(10, "15:45"), ist(11, "09:45"), True),
            ("Sunday, from Friday", ist(13, "15:45"), ist(15, "12:00"), False),
            ("known limit: weekend session", ist(15, "14:00"), ist(15, "15:00"), False),
            ("Monday morning, from Friday", ist(13, "15:45"), ist(16, "09:00"), False),
            ("Monday morning, from Thursday", ist(12, "15:45"), ist(16, "09:00"), True),
        ):
            with self.subTest(name):
                self.assertIs(latest_prices.is_old(fetched, current), expected)


class TestWhoMaySee(LatestCase):
    def test_only_the_approver_reads_prices_and_refreshes(self) -> None:
        now = ist(10, "11:30")
        with self.assertRaises(AuthorizationError):
            self.read(now, viewer=uuid4())
        with self.factory() as session, self.assertRaises(AuthorizationError):
            latest_prices.list_refreshes(session, viewer_user_id=uuid4())
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_latest")
        with self.assertRaises(SourceNotApprovedError):
            self.read(now)

    def test_api(self) -> None:
        settings = Settings(
            environment="test",
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
            allow_public_registration=True,
        )
        api = TestClient(create_app(settings=settings, session_factory=self.factory))
        users = []
        for email in ("owner@example.com", "member@example.com"):  # The first becomes admin.
            body = {"email": email, "display_name": "T", "password": "Correct-Horse-Battery-99"}
            made = api.post("/api/v1/accounts_ops/auth/register", json=body).json()
            token = made["tokens"]["access_token"]
            users.append((made["user"]["user_id"], {"Authorization": f"Bearer {token}"}))
        self.server.quotes = [quote(ISIN_A, ist(10, "11:29"))]
        self.refresh(ist(10, "11:30"))
        url = "/api/v1/market_data/latest-prices"
        params = {"instrument_id": [str(self.ids[ISIN_A])]}
        self.assertEqual(api.get(url, params=params).status_code, 401)
        self.assertEqual(api.get(url, params=params, headers=users[1][1]).status_code, 403)
        # An admin who did not approve the source is refused as well.
        self.assertEqual(api.get(url, params=params, headers=users[0][1]).status_code, 403)
        with self.factory() as session:
            source = session.get_one(DataSourceModel, "upstox_latest")
            source.approved_by_user_id = UUID(users[0][0])
            session.commit()
        (item,) = api.get(url, params=params, headers=users[0][1]).json()
        self.assertEqual(
            (Decimal(item["last_price"]), item["is_old"]), (Decimal("101.5"), True)
        )  # From March.
        (run,) = api.get(f"{url}/refreshes", headers=users[0][1]).json()
        self.assertEqual((run["status"], run["priced"]), ("SUCCEEDED", 1))
        for bad in ({}, {"instrument_id": [str(uuid4())] * 101}):
            self.assertEqual(api.get(url, params=bad, headers=users[0][1]).status_code, 422)


class TestOnPostgres(PostgresTestCase):
    def test_new_source_waits_for_approval(self) -> None:
        source = self.session.get_one(DataSourceModel, "upstox_latest")
        self.assertEqual(
            (source.approval_status, source.permitted_use, source.rate_limits[0]),
            ("PENDING", "PERSONAL_ONLY", {"max_requests": 1, "per_seconds": 1}),
        )

    def test_refresh_is_stored_and_replaced(self) -> None:
        providers._limiters.clear()
        self.addCleanup(providers._limiters.clear)
        factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        owner, instrument = uuid4(), uuid4()
        with factory() as session:
            session.add(
                UserModel(
                    user_id=owner,
                    email=f"{owner}@example.com",
                    display_name="Owner",
                    password_hash="not-a-real-hash",
                    roles=["ADMIN"],
                )
            )
            session.add(
                InstrumentModel(
                    instrument_id=instrument, security_type="EQUITY", is_synthetic=False
                )
            )
            session.flush()
            source = session.get_one(DataSourceModel, "upstox_latest")
            source.approval_status = "APPROVED"
            source.terms_checked_on = date(2026, 1, 5)
            source.approved_at_utc = ist(1, "10:00")
            source.approved_by_user_id = owner
            session.commit()
        server = QuoteServer()
        with httpx.Client(transport=httpx.MockTransport(server)) as client:
            for clock, price in (("11:30", 101.5), ("11:45", 101.9)):
                server.quotes = [quote(ISIN_A, ist(10, clock), last_price=price)]
                result = latest_prices.refresh_if_due(
                    factory,
                    lambda: [(instrument, ISIN_A)],
                    SETTINGS,
                    client,
                    now=lambda c=clock: ist(10, c),
                )
                self.assertEqual(result, "refreshed")
        with factory() as session:
            (stored,) = session.scalars(select(LatestPriceModel)).all()
            self.assertEqual(stored.last_price, Decimal("101.9"))
            for constraint, change in (
                ("tier", {"freshness_tier": "EOD"}),
                ("last", {"last_price": Decimal(0)}),
                ("day", {"volume": None}),
                ("day", {"open": Decimal(500)}),
            ):
                with (
                    self.subTest(constraint, change=change),
                    self.assertRaises(IntegrityError) as caught,
                    session.begin_nested(),
                ):
                    for name, value in change.items():
                        setattr(stored, name, value)
                    session.flush()
                self.assertIn(f"ck_latest_prices_{constraint}", str(caught.exception))
                session.expire_all()


class TestWiring(unittest.TestCase):
    def test_it_runs_only_on_the_single_process_queue(self) -> None:
        app = create_celery_app(Settings(environment="test"))
        if app is None:
            self.skipTest("celery is not installed")
        self.assertEqual(app.conf.task_routes[LATEST_TASK]["queue"], INGESTION_QUEUE)
        entry = app.conf.beat_schedule["refresh-latest-prices"]
        self.assertEqual((entry["task"], entry["options"]["expires"]), (LATEST_TASK, 300))
        self.assertEqual(app.tasks[LATEST_TASK](), "disabled")


if __name__ == "__main__":
    unittest.main()
