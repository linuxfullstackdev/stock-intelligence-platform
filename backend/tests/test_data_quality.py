"""Data-quality tests (SIP-25 / C5). All prices are SYNTHETIC and expected values are by hand.

Trading week used below: Monday 2 to Friday 6 March 2026, then Monday 9 March.
"""

import unittest
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import AuthorizationError
from sip_platform.domains.accounts_ops.models import UserModel
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data import quality
from sip_platform.domains.market_data.contracts import QualityIssueKind as Kind
from sip_platform.domains.market_data.errors import SourceNotApprovedError
from sip_platform.domains.market_data.models import (
    DataSourceModel,
    IngestionRunModel,
    PriceBarEodModel,
    PriceBarIntraday15mModel,
    QualityIssueModel,
    QualityReportModel,
    RawPayloadModel,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.shared_finance.provenance import FreshnessTier
from sip_platform.shared_finance.timezones import IST_ZONE
from sip_platform.workers.celery_app import QUALITY_TASK, create_celery_app
from tests.instrument_fixtures import build_session_factory, row, snapshot
from tests.postgres_case import PostgresTestCase
from tests.source_fixtures import source_row
from tests.test_security_list import make_isin

MON, TUE, WED, THU, FRI = (date(2026, 3, day) for day in range(2, 7))
SAT, NEXT_MON = date(2026, 3, 7), date(2026, 3, 9)
_NOW = datetime(2026, 3, 10, 10, 0, tzinfo=IST_ZONE)
_ISINS = {name: make_isin(f"INE000{name}0101") for name in "ABCD"}


class TestDataQuality(PostgresTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        self.owner_id, self.payloads = uuid4(), {}
        with self.factory() as session:
            for table in reversed(quality.QualityReportModel.metadata.sorted_tables):
                if table.name not in ("source_registry", "users"):
                    session.execute(table.delete())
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
                source.terms_checked_on = date(2026, 1, 5)
                source.approved_at_utc = _NOW
                source.approved_by_user_id = self.owner_id
            listed = [row(name, isin) for name, isin in _ISINS.items()]
            reconcile_snapshot(session, snapshot(date(2026, 1, 5), *listed, tier=FreshnessTier.EOD))
            session.flush()
            page = InstrumentMasterService().search(session)
            self.ids = {item.symbol: item.instrument_id for item in page.items}
            for source_id, timeframe in (("upstox_eod", "1d"), ("upstox_15m", "15m")):
                run_id, self.payloads[source_id] = uuid4(), uuid4()
                session.add(
                    IngestionRunModel(
                        run_id=run_id,
                        source_id=source_id,
                        instrument_id=self.ids["A"],
                        timeframe=timeframe,
                        from_date=MON,
                        to_date=NEXT_MON,
                        status="SUCCEEDED",
                        started_at_utc=_NOW,
                    )
                )
                session.flush()
                session.add(
                    RawPayloadModel(
                        payload_id=self.payloads[source_id],
                        source_id=source_id,
                        first_run_id=run_id,
                        request_path="/synthetic",
                        body_sha256="0" * 64,
                        body="{}",
                        fetched_at_utc=_NOW,
                    )
                )
            session.commit()

    def _values(self, name: str, source_id: str, close: str, revision: int) -> dict[str, object]:
        price = Decimal(close)
        return {
            "instrument_id": self.ids[name],
            "source_id": source_id,
            "revision": revision,
            "freshness_tier": "EOD" if source_id == "upstox_eod" else "DELAYED_15M",
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": 1,
            "adjustment_basis": "UNCONFIRMED",
            "source_timestamp_utc": _NOW,
            "ingested_at_utc": _NOW,
            "payload_id": self.payloads[source_id],
        }

    def daily(self, name: str, closes: dict[date, str], revision: int = 1) -> None:
        with self.factory() as session:
            for day, close in closes.items():
                values = self._values(name, "upstox_eod", close, revision)
                session.add(PriceBarEodModel(trade_date_ist=day, **values))
            session.commit()

    def intraday(self, name: str, bars: dict[date, int], close: str = "100") -> None:
        with self.factory() as session:
            for day, count in bars.items():
                start = datetime.combine(day, time(9, 15), IST_ZONE)
                for number in range(count):
                    values = self._values(name, "upstox_15m", close, 1)
                    stamp = (start + timedelta(minutes=15 * number)).astimezone(UTC)
                    session.add(PriceBarIntraday15mModel(bar_start_utc=stamp, **values))
            session.commit()

    def check(self, now: datetime = _NOW) -> str:
        return quality.run_quality_check(self.factory, InstrumentMasterService(), now=lambda: now)

    def report(self, source_id: str = "upstox_eod"):  # type: ignore[no-untyped-def]
        with self.factory() as session:
            return quality.latest_report(session, source_id, viewer_user_id=self.owner_id)

    def issues(
        self, kind: Kind, source_id: str = "upstox_eod"
    ) -> dict[str, tuple[int, list[date]]]:
        names = {value: key for key, value in self.ids.items()}
        with self.factory() as session:
            page = quality.list_issues(
                session, source_id, viewer_user_id=self.owner_id, kind=kind, limit=100
            )
        return {names[x.instrument_id]: (x.count, list(x.dates)) for x in page.items}

    def _load_week(self) -> None:
        flat = "100"
        self.daily("A", dict.fromkeys((MON, TUE, WED, THU, FRI, SAT, NEXT_MON), flat))
        self.daily("B", dict.fromkeys((MON, WED, THU, FRI, NEXT_MON), flat))
        self.daily("C", dict.fromkeys((MON, TUE, WED, THU, FRI), flat))

    def test_daily_gaps_and_old_data(self) -> None:
        self._load_week()
        self.assertEqual(self.check(), "finished")
        report = self.report()
        # Saturday has 1 of 3 securities, under half, so it is not a trading day. Six remain.
        self.assertEqual((report.trading_days, report.latest_trading_day), (6, NEXT_MON))
        self.assertEqual((report.securities, report.weekdays_since), (4, 0))
        self.assertEqual(self.issues(Kind.NEVER_PRICED), {"D": (1, [])})
        self.assertEqual(self.issues(Kind.OUT_OF_DATE), {"C": (1, [FRI])})
        self.assertEqual(self.issues(Kind.MISSING_DAYS), {"B": (1, [TUE])})
        self.assertEqual(
            (report.never_priced, report.out_of_date, report.missing_days, report.large_moves),
            (1, 1, 1, 0),
        )

    def test_a_later_odd_price_does_not_hide_a_missed_trading_day(self) -> None:
        for name in "ABC":
            self.daily(name, dict.fromkeys((WED, THU, FRI), "100"))
        self.daily("D", dict.fromkeys((WED, THU, SAT), "100"))
        self.check(datetime(2026, 3, 8, 10, 0, tzinfo=IST_ZONE))  # Sunday
        # Friday has 3 of 4 and counts. Saturday has 1 of 4 and does not.
        self.assertEqual(self.report().latest_trading_day, FRI)
        self.assertEqual(self.issues(Kind.OUT_OF_DATE), {"D": (1, [SAT])})

    def test_days_not_yet_due_are_left_out_completely(self) -> None:
        tuesday = date(2026, 3, 10)
        self._load_week()
        for name in "ABC":
            self.daily(name, {tuesday: "500"})
        self.intraday("A", {NEXT_MON: 25, tuesday: 3})
        self.check()  # Tuesday 10:00, so Tuesday is due on Wednesday.
        report = self.report()
        self.assertEqual((report.trading_days, report.latest_trading_day), (6, NEXT_MON))
        self.assertEqual((report.large_moves, report.out_of_date), (0, 1))
        self.assertEqual(self.report("upstox_15m").short_days, 0)

    def test_prices_arriving_during_the_check_wait_for_the_next_report(self) -> None:
        self._load_week()
        collect = quality._collect_days
        self.addCleanup(setattr, quality, "_collect_days", collect)

        def collect_after_a_download(*args: object) -> None:
            self.daily("D", {NEXT_MON: "100"})
            collect(*args)  # type: ignore[arg-type]

        quality._collect_days = collect_after_a_download
        self.check()
        self.assertEqual(self.issues(Kind.NEVER_PRICED), {"D": (1, [])})

    def test_a_failed_check_leaves_nothing_and_can_be_repeated(self) -> None:
        self._load_week()
        write = quality._write_report

        def fail_on_the_second_feed(session, source_id, *args):  # type: ignore[no-untyped-def]
            if source_id == "upstox_15m":
                raise RuntimeError("synthetic failure")
            write(session, source_id, *args)

        quality._write_report = fail_on_the_second_feed
        self.addCleanup(setattr, quality, "_write_report", write)
        with self.assertRaises(RuntimeError):
            self.check()
        with self.factory() as session:
            count = select(func.count()).select_from(QualityReportModel)
            self.assertEqual(session.scalar(count), 0)
            quality._write_report = write
            self.assertEqual(self.check(), "finished")
            self.assertEqual(session.scalar(count), 2)

    def test_exactly_half_is_a_trading_day(self) -> None:
        self.daily("A", dict.fromkeys((MON, TUE, WED), "100"))
        self.daily("B", dict.fromkeys((MON, WED), "100"))
        self.check()
        self.assertEqual(self.report().trading_days, 3)
        self.assertEqual(self.issues(Kind.MISSING_DAYS), {"B": (1, [TUE])})

    def test_securities_listed_later_do_not_hide_earlier_days(self) -> None:
        self.daily("A", dict.fromkeys((MON, TUE, WED, THU), "100"))
        for name in "BCD":
            self.daily(name, dict.fromkeys((WED, THU), "100"))
        self.check()
        # On Monday and Tuesday only A existed, so 1 of 1 had a price.
        self.assertEqual((self.report().trading_days, self.report().missing_days), (4, 0))

    def test_moves_over_twenty_percent_either_way(self) -> None:
        self.daily(
            "A",
            {
                MON: "100",
                TUE: "120",  # +20% exactly: allowed.
                WED: "144.01",  # 120 * 1.2 = 144: over.
                THU: "115.208",  # 144.01 * 0.8 = 115.208: -20% exactly, allowed.
                FRI: "92.1663",  # 115.208 * 0.8 = 92.1664: over.
                NEXT_MON: "92.1663",
            },
        )
        self.check()
        self.assertEqual(self.issues(Kind.LARGE_MOVES), {"A": (2, [FRI, WED])})

    def test_only_the_newest_revision_counts(self) -> None:
        self.daily("A", {MON: "100", TUE: "500", WED: "100"})
        self.daily("A", {TUE: "100"}, revision=2)
        self.check()
        self.assertEqual((self.report().large_moves, self.report().corrected_bars), (0, 1))

    def test_15_minute_feed_uses_both_calendars(self) -> None:
        self._load_week()
        self.intraday("A", {THU: 25, FRI: 24})
        self.intraday("B", {THU: 25, NEXT_MON: 25})
        self.check()
        source = "upstox_15m"
        self.assertEqual(self.issues(Kind.SHORT_DAYS, source), {"A": (1, [FRI])})
        self.assertEqual(self.issues(Kind.MISSING_DAYS, source), {"B": (1, [FRI])})
        self.assertEqual(self.issues(Kind.OUT_OF_DATE, source), {"A": (1, [FRI])})
        self.assertEqual(set(self.issues(Kind.NEVER_PRICED, source)), {"C", "D"})
        self.assertEqual(self.report().short_days, 0)

    def test_a_feed_that_stopped_is_noticed(self) -> None:
        self._load_week()
        self.check(_NOW + timedelta(days=3))  # Friday 13 March; Tuesday to Thursday are missing.
        self.assertEqual(
            (self.report().latest_trading_day, self.report().weekdays_since), (NEXT_MON, 3)
        )

    def test_it_runs_once_a_day_from_ten(self) -> None:
        self._load_week()
        self.assertEqual(self.check(_NOW - timedelta(minutes=1)), "too_early")
        self.assertEqual(self.check(), "finished")
        self.assertEqual(self.check(_NOW + timedelta(hours=2)), "nothing_due")
        self.assertEqual(self.check(_NOW + timedelta(days=1)), "finished")

    def test_old_findings_are_dropped_but_totals_stay(self) -> None:
        self._load_week()
        self.check()
        self.check(_NOW + timedelta(days=7))
        with self.factory() as session:
            days = session.scalars(
                select(QualityReportModel.checked_on)
                .join(
                    QualityIssueModel, QualityIssueModel.report_id == QualityReportModel.report_id
                )
                .distinct()
            ).all()
            reports = session.scalar(select(func.count()).select_from(QualityReportModel))
        self.assertEqual((days, reports), ([date(2026, 3, 17)], 4))

    def test_prices_are_not_changed(self) -> None:
        self._load_week()
        stmt = select(PriceBarEodModel.close, PriceBarEodModel.revision)
        with self.factory() as session:
            before = sorted(session.execute(stmt).all())
        self.check()
        with self.factory() as session:
            self.assertEqual(sorted(session.execute(stmt).all()), before)

    def test_only_the_approver_sees_reports_and_revoked_feeds_are_skipped(self) -> None:
        self._load_week()
        self.check()
        with self.factory() as session:
            other: UUID = uuid4()
            for call in (quality.latest_report, quality.list_issues):
                with self.assertRaises(AuthorizationError):
                    call(session, "upstox_eod", viewer_user_id=other)
            SourceRegistryService().revoke(session, "upstox_eod")
        self.check(_NOW + timedelta(days=1))
        with self.factory() as session:
            with self.assertRaises(SourceNotApprovedError):
                quality.latest_report(session, "upstox_eod", viewer_user_id=self.owner_id)
            newest = dict(
                session.execute(
                    select(
                        QualityReportModel.source_id, func.max(QualityReportModel.checked_on)
                    ).group_by(QualityReportModel.source_id)
                ).all()
            )
        self.assertEqual(newest, {"upstox_eod": date(2026, 3, 10), "upstox_15m": date(2026, 3, 11)})


class TestQualityApiAndSchedule(unittest.TestCase):
    def test_endpoints_need_the_approving_admin(self) -> None:
        factory = build_session_factory()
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
        with factory() as session:
            owner = session.scalar(
                select(UserModel.user_id).where(UserModel.email == "owner@example.com")
            )
            for source_id, approver in (("upstox_eod", owner), ("upstox_15m", uuid4())):
                session.add(
                    source_row(
                        source_id,
                        approval_status="APPROVED",
                        terms_checked_on=MON,
                        approved_at_utc=_NOW,
                        approved_by_user_id=approver,
                    )
                )
            session.commit()
        for suffix in ("", "/issues"):
            url = f"/api/v1/market_data/data-quality/upstox_eod{suffix}"
            self.assertEqual(client.get(url).status_code, 401)
            self.assertEqual(client.get(url, headers=headers[1]).status_code, 403)
            self.assertEqual(client.get(url, headers=headers[0]).status_code, 404)  # No report.
            other = url.replace("upstox_eod", "upstox_15m")
            self.assertEqual(client.get(other, headers=headers[0]).status_code, 403)

    def test_schedule(self) -> None:
        app = create_celery_app(Settings(environment="test"))
        if app is None:
            self.skipTest("celery is not installed")
        self.assertIn(QUALITY_TASK, app.tasks)
        self.assertNotIn(QUALITY_TASK, app.conf.task_routes)
        self.assertEqual(app.conf.beat_schedule["check-data-quality"]["task"], QUALITY_TASK)


if __name__ == "__main__":
    unittest.main()
