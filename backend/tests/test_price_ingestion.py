"""Price ingestion tests (SIP-23 / C3). Prices are SYNTHETIC and the provider is a fake.

The same scenarios run on SQLite and, when SIP_TEST_POSTGRES_URL is set, on TimescaleDB.
"""

import json
import unittest
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import AuthorizationError, ValidationError
from sip_platform.domains.accounts_ops.models import UserModel
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data import jobs, providers
from sip_platform.domains.market_data.contracts import (
    BarQuery,
    BarRequest,
    IngestionRunContract,
    MarketBarContract,
    RunStatus,
)
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.ingestion import ingest_prices, next_range
from sip_platform.domains.market_data.models import (
    DataSourceModel,
    IngestionRunModel,
    PriceBarEodModel,
    RawPayloadModel,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.domains.market_data.service import MarketDataService
from sip_platform.shared_finance.provenance import FreshnessTier
from sip_platform.workers.celery_app import INGESTION_QUEUE, PRICE_TASK, create_celery_app
from tests.instrument_fixtures import (
    ISIN_A,
    ISIN_B,
    ISIN_C,
    build_session_factory,
    index_row,
    row,
    snapshot,
)
from tests.postgres_case import PostgresTestCase
from tests.source_fixtures import source_row

_NOW = datetime(2026, 3, 10, 6, 0, tzinfo=UTC)  # 11:30 IST on 10 March
_YESTERDAY = date(2026, 3, 9)
_SETTINGS = Settings(
    environment="test",
    upstox_analytics_token=SecretStr("synthetic-token-never-real"),
    price_ingestion_enabled=True,
    price_backfill_days_eod=30,
    price_backfill_days_15m=30,
)
_DAILY = {
    "2026-03-05T00:00:00+05:30": "100.10, 101.25, 99.95, 100.70, 1200",
    "2026-03-06T00:00:00+05:30": "100.70, 102.00, 100.05, 101.15, 900",
}


class FakeUpstox:
    """Serves candles by ISIN and date, as the real URL asks for them."""

    def __init__(self) -> None:
        self.candles: dict[str, dict[str, str]] = {ISIN_A: dict(_DAILY)}
        self.paths: list[str] = []
        self.failing: set[str] = set()
        self.blocked = False
        self.during_call: Callable[[], None] | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        parts = request.url.path.split("/")
        isin, last, first = parts[3].split("|")[1], parts[6], parts[7]
        self.paths.append(request.url.path)
        if self.during_call:
            self.during_call()
        if self.blocked:
            return httpx.Response(429, headers={"Retry-After": "600"})
        if isin in self.failing:
            return httpx.Response(400)
        intraday = parts[4] == "minutes"
        rows = [
            f'["{stamp}", {values}, 0]'
            for stamp, values in self.candles.get(isin, {}).items()
            if first <= stamp[:10] <= last and intraday == ("T00:00" not in stamp)
        ]
        body = f'{{"status": "success", "data": {{"candles": [{", ".join(rows)}]}}}}'
        return httpx.Response(200, text=body)


class IngestionScenarios:
    """Behaviour that must hold on both databases. Subclasses provide `factory`."""

    factory: sessionmaker[Session]
    owner_id: UUID

    def prepare(self) -> None:
        providers._limiters.clear()
        self.upstox = FakeUpstox()
        self.client = httpx.Client(transport=httpx.MockTransport(self.upstox))
        self.addCleanup(self.client.close)  # type: ignore[attr-defined]
        self.ids = self.add_instruments(row("AAA", ISIN_A))

    def add_instruments(self, *rows, tier: FreshnessTier = FreshnessTier.EOD) -> dict[str, UUID]:  # type: ignore[no-untyped-def]
        service = InstrumentMasterService()
        with self.factory() as session:
            reconcile_snapshot(session, snapshot(date(2026, 1, 5), *rows, tier=tier))
            session.commit()
            page = service.search(session, limit=100)
            return {item.symbol: item.instrument_id for item in page.items}

    def request(self, timeframe: str = "1d", **changes: object) -> BarRequest:
        values = {
            "instrument_id": self.ids["AAA"],
            "isin": ISIN_A,
            "timeframe": timeframe,
            "from_date": date(2026, 3, 2),
            "to_date": _YESTERDAY,
        }
        return BarRequest.model_validate({**values, **changes})

    def ingest(self, timeframe: str = "1d", **changes: object) -> IngestionRunContract:
        source_id = "upstox_eod" if timeframe == "1d" else "upstox_15m"
        adapter = providers.open_upstox(self.factory, source_id, _SETTINGS, self.client)
        request = self.request(timeframe, **changes)
        return ingest_prices(self.factory, adapter, InstrumentMasterService(), request)

    def read(self, timeframe: str = "1d", viewer: UUID | None = None, **changes: object):  # type: ignore[no-untyped-def]
        source_id = "upstox_eod" if timeframe == "1d" else "upstox_15m"
        request = self.request(timeframe, **changes)
        query = BarQuery.model_validate(request.model_dump(exclude={"isin"}))
        with self.factory() as session:
            return MarketDataService().get_bars(
                session, query, source_id=source_id, viewer_user_id=viewer or self.owner_id
            )

    def count(self, model: type) -> int:
        with self.factory() as session:
            return session.scalar(select(func.count()).select_from(model)) or 0

    def job(self, settings: Settings = _SETTINGS, now: datetime = _NOW, **options):  # type: ignore[no-untyped-def]
        return jobs.run_price_job(
            self.factory,
            InstrumentMasterService(),
            settings,
            self.client,
            now=lambda: now,
            **options,
        )

    # --- storing -------------------------------------------------------------------------

    def test_prices_are_stored_exactly_with_provenance(self) -> None:
        run = self.ingest()
        self.assertEqual((run.status, run.inserted), (RunStatus.SUCCEEDED, 2))
        first, second = self.read()
        self.assertEqual(
            (first.open, first.high, first.low, first.close, first.volume),
            (Decimal("100.10"), Decimal("101.25"), Decimal("99.95"), Decimal("100.70"), 1200),
        )
        # Midnight on 5 March in India is 18:30 UTC on 4 March.
        self.assertEqual(first.bar_timestamp, datetime(2026, 3, 4, 18, 30, tzinfo=UTC))
        self.assertLess(first.bar_timestamp, second.bar_timestamp)
        stamp = first.provenance
        self.assertEqual(
            (stamp.source_id, stamp.freshness_tier, stamp.adjustment_basis),
            ("upstox_eod", FreshnessTier.EOD, "UNCONFIRMED"),
        )
        self.assertEqual(stamp.source_timestamp, first.bar_timestamp)

    def test_every_bar_traces_to_the_raw_response(self) -> None:
        run = self.ingest()
        with self.factory() as session:
            bar = session.scalars(select(PriceBarEodModel).limit(1)).one()
            raw = session.get_one(RawPayloadModel, bar.payload_id)
            self.assertEqual(raw.first_run_id, run.run_id)
            self.assertIn("100.10", raw.body)
            self.assertIn(ISIN_A, raw.request_path)
            self.assertNotIn("synthetic-token", raw.request_path + raw.body)

    def test_repeating_a_run_adds_nothing(self) -> None:
        self.ingest()
        again = self.ingest()
        self.assertEqual((again.inserted, again.revised, again.unchanged), (0, 0, 2))
        self.assertEqual((self.count(PriceBarEodModel), self.count(RawPayloadModel)), (2, 1))

    def test_a_correction_keeps_the_old_value(self) -> None:
        self.ingest()
        self.upstox.candles[ISIN_A]["2026-03-06T00:00:00+05:30"] = (
            "100.70, 102, 100.05, 101.20, 900"
        )
        run = self.ingest()
        self.assertEqual((run.inserted, run.revised, run.unchanged), (0, 1, 1))
        self.assertEqual([bar.close for bar in self.read()], [Decimal("100.70"), Decimal("101.20")])
        with self.factory() as session:
            history = session.execute(
                select(PriceBarEodModel.revision, PriceBarEodModel.close)
                .where(PriceBarEodModel.trade_date_ist == date(2026, 3, 6))
                .order_by(PriceBarEodModel.revision)
            ).all()
        self.assertEqual(
            [tuple(x) for x in history], [(1, Decimal("101.15")), (2, Decimal("101.20"))]
        )
        # Going back to the first value is a change too, not a repeat.
        self.upstox.candles[ISIN_A] = dict(_DAILY)
        self.assertEqual(self.ingest().revised, 1)
        self.assertEqual(self.read()[1].close, Decimal("101.15"))

    def test_15_minute_bars_have_their_own_series_and_day_limits(self) -> None:
        self.upstox.candles[ISIN_A] |= {
            "2026-03-05T09:15:00+05:30": "100, 101, 99, 100.5, 10",
            "2026-03-05T15:15:00+05:30": "100.5, 101, 100, 100.7, 20",
            "2026-03-06T09:15:00+05:30": "100.7, 102, 100, 101, 30",
        }
        self.assertEqual(self.ingest("15m").inserted, 3)
        self.assertEqual(self.count(PriceBarEodModel), 0)
        day = date(2026, 3, 5)
        bars: tuple[MarketBarContract, ...] = self.read("15m", from_date=day, to_date=day)
        self.assertEqual([bar.volume for bar in bars], [10, 20])
        self.assertEqual(bars[0].bar_timestamp, datetime(2026, 3, 5, 3, 45, tzinfo=UTC))
        self.assertEqual(bars[0].provenance.freshness_tier, FreshnessTier.DELAYED_15M)

    # --- failures ------------------------------------------------------------------------

    def test_unusable_data_is_kept_raw_but_never_stored_as_prices(self) -> None:
        self.upstox.candles[ISIN_A]["2026-03-06T00:00:00+05:30"] = "100, 90, 95, 100, 1"
        run = self.ingest()
        self.assertEqual((run.status, run.error_code), (RunStatus.FAILED, "provider_error"))
        self.assertIsNotNone(run.finished_at)
        self.assertEqual((self.count(PriceBarEodModel), self.count(RawPayloadModel)), (0, 1))

    def test_revocation_during_a_download_stores_no_prices(self) -> None:
        def revoke() -> None:
            with self.factory() as session:
                SourceRegistryService().revoke(session, "upstox_eod")

        self.upstox.during_call = revoke
        run = self.ingest()
        self.assertEqual((run.status, run.error_code), (RunStatus.FAILED, "source_not_approved"))
        self.assertEqual(self.count(PriceBarEodModel), 0)

    def test_revocation_just_before_saving_stores_no_prices(self) -> None:
        adapter = providers.open_upstox(self.factory, "upstox_eod", _SETTINGS, self.client)
        parse = adapter.parse

        def parse_then_revoke(raw, request):  # type: ignore[no-untyped-def]
            bars = parse(raw, request)
            with self.factory() as session:
                SourceRegistryService().revoke(session, "upstox_eod")
            return bars

        adapter.parse = parse_then_revoke  # type: ignore[method-assign]
        run = ingest_prices(self.factory, adapter, InstrumentMasterService(), self.request())
        self.assertEqual((run.status, run.error_code), (RunStatus.FAILED, "source_not_approved"))
        self.assertEqual(self.count(PriceBarEodModel), 0)

    def test_an_interrupted_run_is_closed_by_the_next_one(self) -> None:
        with self.factory() as session:
            session.add(
                IngestionRunModel(
                    run_id=uuid4(),
                    source_id="upstox_eod",
                    instrument_id=self.ids["AAA"],
                    timeframe="1d",
                    from_date=date(2026, 3, 2),
                    to_date=_YESTERDAY,
                    status="RUNNING",
                    started_at_utc=_NOW,
                )
            )
            session.commit()
        self.ingest()
        with self.factory() as session:
            found = session.execute(
                select(IngestionRunModel.status, IngestionRunModel.error_code)
            ).all()
        self.assertEqual(
            {tuple(x) for x in found}, {("FAILED", "interrupted"), ("SUCCEEDED", None)}
        )

    def test_wrong_isin_and_synthetic_instruments_are_refused(self) -> None:
        with self.assertRaises(ValidationError):
            self.ingest(isin=ISIN_B)
        with self.factory() as session:
            synthetic = session.get_one(DataSourceModel, "synthetic_dev_fixture")
            self.assertEqual(synthetic.freshness_tier, "SYNTHETIC")
            session.execute(text("UPDATE instruments SET is_synthetic = true"))
            session.commit()
        with self.assertRaises(ValidationError):
            self.ingest()
        self.assertEqual((self.count(IngestionRunModel), self.upstox.paths), (0, []))

    def test_a_source_with_a_retention_limit_is_refused(self) -> None:
        with self.factory() as session:
            session.get_one(DataSourceModel, "upstox_eod").retention_ttl_days = 1
            session.commit()
        with self.assertRaises(ValidationError):
            self.ingest()
        self.assertEqual((self.count(RawPayloadModel), self.upstox.paths), (0, []))
        with self.assertLogs(jobs._log, "WARNING") as logs:  # type: ignore[attr-defined]
            self.job()
        self.assertIn("refused before it started: validation_error", logs.output[0])

    # --- who may see prices --------------------------------------------------------------

    def test_personal_use_prices_are_shown_only_to_the_approver(self) -> None:
        self.ingest()
        self.assertEqual(len(self.read()), 2)
        with self.assertRaises(AuthorizationError):
            self.read(viewer=uuid4())

    def test_revoked_source_shows_no_stored_prices(self) -> None:
        self.ingest()
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_eod")
        with self.assertRaises(SourceNotApprovedError):
            self.read()

    # --- the scheduled job ---------------------------------------------------------------

    def test_job_backfills_then_fetches_only_what_is_new(self) -> None:
        self.assertEqual(self.job(), ("finished", 2, 0))  # Daily and 15-minute.
        self.assertIn("/days/1/2026-03-09/2026-02-08", self.upstox.paths[0])
        self.upstox.paths.clear()
        self.assertEqual(self.job(), ("finished", 0, 0))
        self.assertEqual(self.upstox.paths, [])
        self.job(now=_NOW + timedelta(days=1))
        # The last 7 days are fetched again to catch corrections: 3 to 9 March, plus the 10th.
        self.assertIn("/days/1/2026-03-10/2026-03-03", self.upstox.paths[0])

    def test_a_longer_history_is_fetched_when_asked_for(self) -> None:
        self.job()
        with self.factory() as session:
            found = next_range(
                session,
                "upstox_eod",
                self.ids["AAA"],
                "1d",
                today_ist=date(2026, 3, 10),
                backfill_days=60,
            )
        self.assertEqual(found, (date(2026, 1, 9), _YESTERDAY))

    def test_a_long_download_stops_on_time_and_continues_later(self) -> None:
        seconds = [0.0]

        def slow_call() -> None:
            seconds[0] += jobs.TIME_BUDGET_SECONDS * 0.4

        self.upstox.during_call = slow_call
        long = _SETTINGS.model_copy(
            update={"price_backfill_days_eod": 1, "price_backfill_days_15m": 100}
        )
        summary = self.job(long, clock=lambda: seconds[0])  # One daily call, then two of 15m.
        self.assertEqual((summary.outcome, len(self.upstox.paths)), ("out_of_time", 3))
        self.upstox.during_call = None
        self.upstox.paths.clear()
        self.assertEqual(self.job(long), ("finished", 1, 0))
        # 100 days back is 30 November; two 28-day pieces reach 24 January. Overlap: 7 days.
        self.assertTrue(self.upstox.paths[0].endswith("/2026-02-14/2026-01-18"))
        self.assertIn("/2026-03-09/", self.upstox.paths[-1])

    def test_a_gap_between_downloads_is_filled(self) -> None:
        self.ingest(from_date=date(2026, 2, 8), to_date=date(2026, 2, 12))
        self.ingest(from_date=date(2026, 3, 1), to_date=_YESTERDAY)
        self.job()
        self.assertIn("/days/1/2026-03-09/2026-02-08", self.upstox.paths[2])

    def test_yesterday_is_decided_in_india(self) -> None:
        self.job(now=datetime(2026, 3, 9, 19, 0, tzinfo=UTC))  # 00:30 IST on 10 March
        self.assertIn("/2026-03-09/", self.upstox.paths[0])

    def test_job_retries_a_failing_security_three_times_a_day(self) -> None:
        self.upstox.failing.add(ISIN_A)
        for _ in range(3):
            self.assertEqual(self.job().failed, 2)
        self.upstox.paths.clear()
        self.assertEqual(self.job(), ("finished", 0, 0))
        self.assertEqual(self.upstox.paths, [])
        self.upstox.failing.clear()
        self.assertEqual(self.job(now=_NOW + timedelta(days=1)).succeeded, 2)

    def test_job_stops_calling_a_provider_that_blocks_it(self) -> None:
        self.upstox.blocked = True
        self.assertEqual(self.job(), ("provider_busy", 0, 1))
        self.assertEqual(len(self.upstox.paths), 1)  # Neither retried nor tried on the other feed.
        self.upstox.blocked = False
        self.assertEqual(self.job(), ("finished", 2, 0))

    def test_job_stops_a_feed_after_repeated_failures(self) -> None:
        limit = jobs.MAX_FAILURES_IN_A_ROW
        original = jobs._targets
        self.addCleanup(setattr, jobs, "_targets", original)  # type: ignore[attr-defined]
        jobs._targets = lambda *_: [(self.ids["AAA"], ISIN_A)] * (limit + 3)  # type: ignore[assignment]
        cap = jobs.MAX_FAILURES_PER_DAY
        self.addCleanup(setattr, jobs, "MAX_FAILURES_PER_DAY", cap)  # type: ignore[attr-defined]
        jobs.MAX_FAILURES_PER_DAY = 99
        self.upstox.failing.add(ISIN_A)
        self.assertEqual(self.job(), ("feed_stopped", 0, 2 * limit))

    def test_job_is_off_by_default_and_respects_time_and_approval(self) -> None:
        self.assertFalse(Settings.model_fields["price_ingestion_enabled"].default)
        off = _SETTINGS.model_copy(update={"price_ingestion_enabled": False})
        self.assertEqual(self.job(off).outcome, "disabled")
        ticks = iter([0.0, float(jobs.TIME_BUDGET_SECONDS)])
        self.assertEqual(self.job(clock=lambda: next(ticks)).outcome, "out_of_time")
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_eod")
            SourceRegistryService().revoke(session, "upstox_15m")
        self.assertEqual(self.job(), ("feed_unavailable", 0, 0))
        self.assertEqual(self.upstox.paths, [])


class TestPriceIngestionOnSqlite(IngestionScenarios, unittest.TestCase):
    def setUp(self) -> None:
        self.factory = build_session_factory()
        self.owner_id = uuid4()
        with self.factory() as session:
            session.add(source_row("synthetic_dev_fixture"))
            for source_id, tier in (("upstox_eod", "EOD"), ("upstox_15m", "DELAYED_15M")):
                session.add(
                    source_row(
                        source_id,
                        freshness_tier=tier,
                        approval_status="APPROVED",
                        terms_checked_on=date(2026, 1, 5),
                        approved_at_utc=_NOW,
                        approved_by_user_id=self.owner_id,
                    )
                )
            session.commit()
        self.prepare()

    def test_job_skips_what_cannot_or_must_not_be_fetched(self) -> None:
        self.factory = build_session_factory()
        self.add_instruments(
            row("AAA", ISIN_A), row("AAA2", ISIN_A, series="BE"), index_row("SYNIDX")
        )
        with self.factory() as session:
            found = jobs._targets(session, InstrumentMasterService())
        self.assertEqual([isin for _, isin in found], [ISIN_A])
        self.factory = build_session_factory()
        self.add_instruments(row("CCC", ISIN_C), tier=FreshnessTier.SYNTHETIC)
        with self.factory() as session:
            self.assertEqual(jobs._targets(session, InstrumentMasterService()), [])


class TestPriceIngestionOnPostgres(IngestionScenarios, PostgresTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        self.owner_id = uuid4()
        with self.factory() as session:
            session.execute(
                text(
                    "TRUNCATE price_bars_eod, price_bars_intraday_15m, raw_price_payloads, "
                    "ingestion_runs, instruments, instrument_snapshots CASCADE"
                )
            )
            session.add(
                UserModel(
                    user_id=self.owner_id,
                    email=f"{self.owner_id}@example.com",
                    display_name="Owner",
                    password_hash="not-a-real-hash",
                    roles=["ADMIN"],
                )
            )
            session.flush()
            for source_id in ("upstox_eod", "upstox_15m"):
                source = session.get_one(DataSourceModel, source_id)
                source.approval_status = "APPROVED"
                source.retention_ttl_days = None
                source.terms_checked_on = date(2026, 1, 5)
                source.approved_at_utc = _NOW
                source.approved_by_user_id = self.owner_id
            session.commit()
        self.prepare()

    def test_price_tables_are_compressed_hypertables(self) -> None:
        found = self.session.execute(
            text(
                "SELECT h.hypertable_name, h.compression_enabled, d.time_interval::text "
                "FROM timescaledb_information.hypertables h "
                "JOIN timescaledb_information.dimensions d USING (hypertable_name) ORDER BY 1"
            )
        ).all()
        self.assertEqual(
            [(x[0], x[1]) for x in found],
            [("price_bars_eod", True), ("price_bars_intraday_15m", True)],
        )
        policies = self.session.scalar(
            text(
                "SELECT count(*) FROM timescaledb_information.jobs "
                "WHERE proc_name = 'policy_compression' AND config->>'compress_after' = '90 days'"
            )
        )
        self.assertEqual(policies, 2)

    def test_corrections_work_after_compression(self) -> None:
        self.ingest()
        with self.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(
                text("SELECT compress_chunk(c) FROM show_chunks('price_bars_eod') c")
            )
        self.assertEqual(self.ingest().unchanged, 2)
        self.upstox.candles[ISIN_A]["2026-03-05T00:00:00+05:30"] = "100, 101, 99, 100, 5"
        self.assertEqual(self.ingest().revised, 1)
        self.assertEqual(self.read()[0].volume, 5)

    def test_two_identical_downloads_at_once_both_succeed(self) -> None:
        together = Barrier(2, timeout=10)
        self.upstox.during_call = lambda: (together.wait(), None)[1]
        with ThreadPoolExecutor(2) as pool:
            for _ in range(5):
                runs = list(pool.map(lambda _: self.ingest(), range(2)))
                self.assertEqual({run.status for run in runs}, {RunStatus.SUCCEEDED})
                with self.factory() as session:
                    session.execute(text("TRUNCATE price_bars_eod, raw_price_payloads CASCADE"))
                    session.commit()

    def test_only_one_job_runs_at_a_time(self) -> None:
        with jobs._only_one(self.factory, "price-ingestion:upstox") as acquired:
            self.assertTrue(acquired)
            self.assertEqual(self.job().outcome, "already_running")
        self.assertEqual(self.job().outcome, "finished")

    def test_database_rejects_impossible_bars_and_mixed_tiers(self) -> None:
        self.ingest()
        for constraint, change in (
            ("tier", "freshness_tier = 'DELAYED_15M'"),
            ("ohlc", "high = 1"),
            ("volume", "volume = -1"),
        ):
            with (
                self.subTest(constraint),
                self.assertRaises(IntegrityError) as caught,
                self.session.begin_nested(),
            ):
                self.session.execute(text(f"UPDATE price_bars_eod SET {change}"))
            self.assertIn(f"ck_price_bars_eod_{constraint}", str(caught.exception))


class TestIngestionRunsApi(unittest.TestCase):
    """Failed downloads are visible to an admin, without prices."""

    def test_only_an_admin_can_list_runs(self) -> None:
        factory = build_session_factory()
        with factory() as session:
            for status in ("SUCCEEDED", "FAILED"):
                session.add(
                    IngestionRunModel(
                        run_id=uuid4(),
                        source_id="upstox_eod",
                        instrument_id=uuid4(),
                        timeframe="1d",
                        from_date=date(2026, 3, 2),
                        to_date=_YESTERDAY,
                        status=status,
                        started_at_utc=_NOW,
                    )
                )
            session.commit()
        settings = Settings(
            environment="test",
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
            allow_public_registration=True,
        )
        client = TestClient(create_app(settings=settings, session_factory=factory))
        headers = []
        for email in ("owner@example.com", "member@example.com"):  # The first becomes admin.
            body = {"email": email, "display_name": "T", "password": "Correct-Horse-Battery-99"}
            made = client.post("/api/v1/accounts_ops/auth/register", json=body).json()
            headers.append({"Authorization": f"Bearer {made['tokens']['access_token']}"})
        url = "/api/v1/market_data/ingestion-runs"
        self.assertEqual(client.get(url).status_code, 401)
        self.assertEqual(client.get(url, headers=headers[1]).status_code, 403)
        page = client.get(url, params={"status": "FAILED"}, headers=headers[0]).json()
        self.assertEqual((page["total"], page["items"][0]["status"]), (1, "FAILED"))
        self.assertNotIn("close", json.dumps(page))
        self.assertEqual(client.get(url, params={"limit": 0}, headers=headers[0]).status_code, 422)


class TestWorkerWiring(unittest.TestCase):
    """The job must reach only the single-process queue, and must not pile up."""

    def test_schedule_and_queue(self) -> None:
        app = create_celery_app(Settings(environment="test"))
        if app is None:
            self.skipTest("celery is not installed")
        self.assertIn(PRICE_TASK, app.tasks)
        self.assertEqual(app.conf.task_routes[PRICE_TASK]["queue"], INGESTION_QUEUE)
        entry = app.conf.beat_schedule["ingest-prices"]
        self.assertEqual((entry["task"], entry["options"]["expires"]), (PRICE_TASK, 1800))
        self.assertLess(jobs.TIME_BUDGET_SECONDS, entry["schedule"])
        self.assertEqual(app.tasks[PRICE_TASK](), {"outcome": "disabled"})


if __name__ == "__main__":
    unittest.main()
