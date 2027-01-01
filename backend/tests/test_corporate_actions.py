"""Corporate actions from download to adjusted prices (SIP-24 / C4).

Prices are SYNTHETIC and the provider is a fake. The scenarios run on SQLite and, when
SIP_TEST_POSTGRES_URL is set, on PostgreSQL.
"""

import unittest
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.api.app import create_app
from sip_platform.core.config import Settings
from sip_platform.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from sip_platform.domains.accounts_ops.models import AuditEventModel, UserModel
from sip_platform.domains.instruments.reconciliation import reconcile_snapshot
from sip_platform.domains.instruments.service import InstrumentMasterService
from sip_platform.domains.market_data import corporate_actions, jobs, providers, scale
from sip_platform.domains.market_data.contracts import (
    BarQuery,
    OwnerActionRequest,
    OwnerCheckRequest,
    OwnerMoveRequest,
    PriceSeriesContract,
)
from sip_platform.domains.market_data.models import (
    CorporateActionCheckModel,
    CorporateActionModel,
    CorporateActionReadModel,
    DataSourceModel,
    HistoryRefreshModel,
    PriceBarEodModel,
    PriceBreakModel,
)
from sip_platform.domains.market_data.registry import SourceRegistryService
from sip_platform.domains.market_data.scale import read_series
from sip_platform.shared_finance.provenance import FreshnessTier
from sip_platform.shared_finance.timezones import to_ist
from tests.instrument_fixtures import ISIN_A, ISIN_B, build_session_factory, row, snapshot
from tests.postgres_case import PostgresTestCase
from tests.source_fixtures import source_row

EX_DATE = date(2026, 3, 11)  # A Wednesday.
SETTINGS = Settings(
    environment="test",
    upstox_analytics_token=SecretStr("synthetic-token-never-real"),
    price_ingestion_enabled=True,
    price_backfill_days_eod=30,
    price_backfill_days_15m=30,
)
FIELDS = ["name", "ex_date", "ratio", "amount", "details"]
SOURCES = {
    "upstox_eod": "EOD",
    "upstox_15m": "DELAYED_15M",
    "upstox_corporate_actions": "EOD",
}


def event(name: str, ratio: str | None, ex_date: date = EX_DATE, amount: float = 0.0):
    return {
        "name": name,
        "expiry_date": ex_date.strftime("%d %b %Y"),
        "amount": amount,
        "ratio": ratio,
        "event_details": [],
    }


class FakeUpstox:
    """One price per day and share. Each day opens, trades and closes at that price."""

    def __init__(self) -> None:
        self.prices: dict[str, dict[date, Decimal]] = {ISIN_A: {}, ISIN_B: {}}
        self.actions: dict[str, list[object]] = {ISIN_A: [], ISIN_B: []}
        self.candle_paths: list[str] = []
        self.action_calls: list[str] = []
        self.failing_candles = False
        self.failing_intraday = False
        self.action_status = 200

    def trade(self, first: date, last: date, price: str, isin: str = ISIN_A) -> None:
        day = first
        while day <= last:
            if day.weekday() < 5:
                self.prices[isin][day] = Decimal(price)
            day += timedelta(days=1)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        parts = request.url.path.split("/")
        if "fundamentals" in parts:
            self.action_calls.append(parts[3])
            if self.action_status != 200:
                return httpx.Response(self.action_status, headers={"Retry-After": "600"})
            return httpx.Response(200, json={"status": "success", "data": self.actions[parts[3]]})
        isin, last, first = parts[3].split("|")[1], parts[6], parts[7]
        self.candle_paths.append(request.url.path)
        intraday = parts[4] == "minutes"
        if self.failing_candles or (intraday and self.failing_intraday):
            return httpx.Response(400)
        clocks = ("09:15", "15:15") if intraday else ("00:00",)
        candles = [
            f'["{day}T{clock}:00+05:30", {price}, {price}, {price}, {price}, 1000, 0]'
            for day, price in self.prices[isin].items()
            for clock in clocks
            if first <= str(day) <= last
        ]
        body = f'{{"status": "success", "data": {{"candles": [{", ".join(candles)}]}}}}'
        return httpx.Response(200, text=body)


class Scenarios:
    """Behaviour that must hold on both databases. Subclasses provide `factory`."""

    factory: sessionmaker[Session]
    owner_id: UUID

    def prepare(self) -> None:
        providers._limiters.clear()
        self.addCleanup(providers._limiters.clear)
        self.upstox = FakeUpstox()
        self.client = httpx.Client(transport=httpx.MockTransport(self.upstox))
        self.addCleanup(self.client.close)
        with self.factory() as session:
            reconcile_snapshot(
                session,
                snapshot(date(2026, 1, 5), row("AAA", ISIN_A), tier=FreshnessTier.EOD),
            )
            session.commit()
            (item,) = InstrumentMasterService().search(session, limit=10).items
            self.share = item.instrument_id
        self.moment = datetime(2026, 3, 10, 2, 0, tzinfo=UTC)

    def now(self) -> datetime:
        self.moment += timedelta(milliseconds=1)  # A real clock never stands still.
        return self.moment

    def job(self, day: int | None = None, hour: int = 2) -> jobs.JobSummary:
        """Run the job in March. Hour 2 UTC is 07:30 in India, before the market opens."""
        if day is not None:
            self.moment = datetime(2026, 3, day, hour, 0, tzinfo=UTC)
        return jobs.run_price_job(
            self.factory, InstrumentMasterService(), SETTINGS, self.client, now=self.now
        )

    def series(
        self, source_id: str = "upstox_eod", first: date = date(2026, 2, 20)
    ) -> PriceSeriesContract:
        query = BarQuery.model_validate(
            {
                "instrument_id": self.share,
                "timeframe": "1d" if source_id == "upstox_eod" else "15m",
                "from_date": first,
                "to_date": date(2026, 3, 31),
            }
        )
        with self.factory() as session:
            return read_series(
                session,
                query,
                source_id=source_id,
                viewer_user_id=self.owner_id,
                current=self.moment,
            )

    def closes(self, source_id: str = "upstox_eod") -> set[Decimal]:
        return {bar.close for bar in self.series(source_id).bars}

    def count(self, model: type) -> int:
        with self.factory() as session:
            return session.scalar(select(func.count()).select_from(model)) or 0

    def states(self) -> dict[str, tuple[str, str]]:
        """Newest state and method per feed."""
        with self.factory() as session:
            rows = session.scalars(
                select(CorporateActionCheckModel).order_by(CorporateActionCheckModel.check_id)
            )
            return {item.source_id: (item.state, item.method) for item in rows}

    def assertSettled(self, price: str) -> None:  # noqa: N802
        for source_id in ("upstox_eod", "upstox_15m"):
            found = self.series(source_id)
            self.assertEqual({bar.close for bar in found.bars}, {Decimal(price)}, source_id)
            self.assertEqual(found.adjustment_basis, "SPLIT_BONUS_ADJUSTED", source_id)
            self.assertEqual(found.comparable_bars, found.bars)

    def before_the_event(self) -> None:
        """Prices are 200 up to 10 March and were downloaded before the ex-date."""
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 10), "200")
        self.assertEqual(self.job(10), ("finished", 2, 0))

    # --- a new event --------------------------------------------------------------------

    def test_provider_adjusts_on_time(self) -> None:
        self.before_the_event()
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 11), "100")  # History rewritten.
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:1")]
        self.job(12)
        # The 7-day repeat brought new prices next to old ones, so nothing may be used yet.
        found = self.series()
        self.assertEqual((found.comparable_from, found.comparable_bars), (None, ()))
        self.assertEqual(found.adjustment_basis, "UNCONFIRMED")
        self.job()
        self.assertEqual(
            self.states(),
            {"upstox_eod": ("ADJUSTED", "REWRITE"), "upstox_15m": ("ADJUSTED", "REWRITE")},
        )
        self.assertSettled("100")
        self.assertEqual(self.series().applied_events, ())

    def provider_misses_the_event(self) -> None:
        self.before_the_event()
        self.upstox.trade(EX_DATE, EX_DATE, "100")  # Earlier days stay at 200.
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:1")]
        self.job(12)
        found = self.series()
        self.assertEqual((found.breaks, found.comparable_from), ((EX_DATE,), EX_DATE))
        self.assertEqual(self.count(PriceBreakModel), 1)
        self.job()  # The jump made the records due at once.
        self.assertEqual(
            self.states(),
            {
                "upstox_eod": ("NOT_ADJUSTED", "REWRITE"),
                "upstox_15m": ("NOT_ADJUSTED", "REWRITE"),
            },
        )

    def test_provider_misses_an_event_and_we_adjust(self) -> None:
        self.provider_misses_the_event()
        self.assertSettled("100")
        found = self.series()
        by_day = {to_ist(bar.bar_timestamp).date(): bar for bar in found.bars}
        self.assertEqual(by_day[date(2026, 3, 10)].volume, 2000)
        self.assertEqual(by_day[EX_DATE].volume, 1000)
        (applied,) = found.applied_events
        self.assertEqual((applied.ex_date, applied.price_factor), (EX_DATE, "1/2"))
        self.assertEqual(self.count(PriceBreakModel), 0)
        with self.factory() as session:  # What was downloaded is unchanged.
            stored = session.scalars(select(PriceBarEodModel.close).distinct()).all()
        self.assertEqual(set(stored), {Decimal(200), Decimal(100)})

    def test_provider_adjusts_late_and_is_never_adjusted_twice(self) -> None:
        self.provider_misses_the_event()
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 12), "100")
        self.job(13)
        self.assertEqual(self.series().comparable_bars, ())
        self.assertNotIn(Decimal(50), self.closes())
        self.job()
        self.assertEqual(self.states()["upstox_eod"], ("ADJUSTED", "REWRITE"))
        self.assertSettled("100")

    def days_after_the_missed_event(self, *days: int) -> None:
        self.provider_misses_the_event()
        for day in days:
            self.upstox.trade(date(2026, 3, 12), date(2026, 3, day - 1), "100")
            self.job(day)
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 18), "100")  # Now it is rewritten.

    def test_a_late_change_seen_on_one_repeated_day_is_noticed(self) -> None:
        self.days_after_the_missed_event(13, 16, 17)
        requests = self.count(HistoryRefreshModel)
        self.job(18)  # Repeats 10 to 16 March, so one day from before the event.
        self.assertEqual(self.count(HistoryRefreshModel), requests + 2)
        self.assertEqual(self.series().comparable_bars, ())
        self.job()
        self.assertEqual(self.states()["upstox_eod"], ("ADJUSTED", "REWRITE"))
        self.assertSettled("100")

    def test_a_change_too_late_for_the_repeat_keeps_the_old_scale_and_factor(self) -> None:
        self.days_after_the_missed_event(13, 16, 17, 18)
        requests = self.count(HistoryRefreshModel)
        self.job(19)  # Repeats 11 to 17 March only, where nothing changed.
        self.assertEqual(self.count(HistoryRefreshModel), requests)
        self.assertSettled("100")

    def test_a_split_and_a_bonus_on_one_day(self) -> None:
        self.before_the_event()
        self.upstox.trade(EX_DATE, EX_DATE, "20")  # 200 x 1/5 x 1/2
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:1"), event("Split", "2:10")]
        self.job(12)
        self.job()
        self.assertSettled("20")

    def test_two_events_where_only_the_later_one_was_adjusted(self) -> None:
        later = date(2026, 3, 13)
        self.before_the_event()
        # Real prices: 200, then 100 from the bonus, then 20 from the split.
        # Upstox applied only the split, so it sends 40, then 20 throughout.
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 10), "40")
        self.upstox.trade(EX_DATE, date(2026, 3, 13), "20")
        self.upstox.actions[ISIN_A] = [
            event("Bonus", "1:1"),
            event("Split", "2:10", later),
        ]
        self.job(16)
        self.job()
        self.job()
        with self.factory() as session:
            found = {
                item.ex_date: item.state
                for item in session.scalars(
                    select(CorporateActionCheckModel)
                    .where(CorporateActionCheckModel.source_id == "upstox_eod")
                    .order_by(CorporateActionCheckModel.check_id)
                )
            }
        self.assertEqual(found, {later: "ADJUSTED", EX_DATE: "NOT_ADJUSTED"})
        self.assertSettled("20")

    # --- full downloads ------------------------------------------------------------------

    def test_an_interrupted_full_download_never_gives_a_usable_series(self) -> None:
        self.before_the_event()
        self.upstox.trade(date(2026, 2, 2), EX_DATE, "100")
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:1")]
        self.upstox.failing_intraday = True
        self.job(12)
        self.assertEqual(self.series().comparable_bars, ())
        self.job()
        self.assertEqual(self.series("upstox_15m").comparable_bars, ())
        self.assertEqual(self.series().adjustment_basis, "SPLIT_BONUS_ADJUSTED")
        self.upstox.failing_intraday = False
        self.job()
        self.assertSettled("100")

    def test_a_full_download_that_was_not_closed_is_closed_by_the_next_job(self) -> None:
        self.before_the_event()
        self.upstox.trade(date(2026, 2, 2), EX_DATE, "100")
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:1")]
        self.job(12)
        with patch.object(jobs, "after_download", side_effect=RuntimeError("stopped")):
            self.job()
        self.assertEqual(self.series().comparable_bars, ())
        self.upstox.candle_paths.clear()
        self.job()
        self.assertEqual(self.upstox.candle_paths, [])
        self.assertSettled("100")

    def test_a_day_left_out_of_a_full_download_is_not_mixed_in(self) -> None:
        """A bonus of 1:10 is too small to show as a jump, so the gap itself must be noticed."""
        left_out = date(2026, 2, 24)
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 10), "110")
        self.job(10)
        self.upstox.trade(date(2026, 2, 2), EX_DATE, "100")
        del self.upstox.prices[ISIN_A][left_out]
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:10")]
        self.job(12)
        self.job()
        for source_id in ("upstox_eod", "upstox_15m"):
            found = self.series(source_id)
            self.assertEqual(found.comparable_from, date(2026, 2, 25), source_id)
            self.assertEqual(found.adjustment_basis, "UNCONFIRMED")
            self.assertEqual({bar.close for bar in found.comparable_bars}, {Decimal(100)})
            later = self.series(source_id, first=date(2026, 2, 25))
            self.assertEqual(later.adjustment_basis, "SPLIT_BONUS_ADJUSTED")

    def test_a_left_out_day_is_harmless_when_nothing_was_rewritten(self) -> None:
        self.before_the_event()
        self.upstox.trade(EX_DATE, EX_DATE, "100")
        del self.upstox.prices[ISIN_A][date(2026, 2, 24)]
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:1")]
        self.job(12)
        self.job()
        self.assertSettled("100")

    def test_ordinary_corrections_ask_for_nothing(self) -> None:
        self.before_the_event()
        self.upstox.trade(date(2026, 3, 10), date(2026, 3, 11), "199")
        self.upstox.prices[ISIN_A][date(2026, 3, 9)] = Decimal("193")
        self.job(12)
        self.assertEqual(self.count(HistoryRefreshModel), 0)
        self.assertEqual(self.series().adjustment_basis, "SPLIT_BONUS_ADJUSTED")

    def test_a_change_during_a_read_is_noticed(self) -> None:
        self.provider_misses_the_event()
        original = scale.read_bars

        def read_then_change(*args: object, **options: object) -> object:
            bars = original(*args, **options)
            with self.factory() as session:
                corporate_actions.request_refresh(
                    session, self.share, "REWRITTEN", self.now(), ["upstox_eod"]
                )
                session.commit()
            return bars

        with patch.object(scale, "read_bars", side_effect=read_then_change):
            self.assertEqual(self.series().comparable_bars, ())

    # --- past events and records ----------------------------------------------------------

    def test_past_events_are_tested_by_the_gap_without_a_new_download(self) -> None:
        past = date(2026, 2, 25)
        for name, earlier, expected in (
            ("missed", "300", "NOT_ADJUSTED"),
            ("applied", "100", "ADJUSTED"),
        ):
            with self.subTest(name):
                self.setUp()
                self.upstox.trade(date(2026, 2, 2), date(2026, 2, 24), earlier)
                self.upstox.trade(past, date(2026, 3, 9), "100")
                self.upstox.actions[ISIN_A] = [event("Bonus", "2:1", past)]
                self.job(10)
                self.assertEqual(self.states()["upstox_eod"], (expected, "GAP"))
                self.assertEqual(self.count(HistoryRefreshModel), 0)
                self.assertSettled("100")

    def test_repeating_everything_adds_nothing(self) -> None:
        self.provider_misses_the_event()
        tables = (
            CorporateActionModel,
            CorporateActionCheckModel,
            HistoryRefreshModel,
            PriceBarEodModel,
        )
        before = [self.count(table) for table in tables]
        calls = len(self.upstox.action_calls)
        for _ in range(3):
            self.assertEqual(self.job(), ("finished", 0, 0))
        self.assertEqual(len(self.upstox.action_calls), calls)
        self.job(20)  # A week later the records are read again, with the same content.
        self.assertEqual(len(self.upstox.action_calls), calls + 1)
        self.assertEqual([self.count(table) for table in tables][:3], before[:3])

    def test_a_record_that_disappears_is_withdrawn_but_an_empty_answer_proves_nothing(self) -> None:
        self.provider_misses_the_event()
        self.upstox.actions[ISIN_A] = []
        self.job(20)
        self.assertSettled("100")
        dividend = event("Dividend", None, date(2026, 3, 2), 5.5)
        self.upstox.actions[ISIN_A] = [dividend]
        self.job(28)
        found = self.series()
        # Without the event the jump is unexplained again, so nothing before it may be used.
        self.assertEqual((found.breaks, found.comparable_from), ((EX_DATE,), EX_DATE))
        with self.factory() as session:
            rows = session.scalars(select(CorporateActionModel)).all()
        self.assertEqual(
            {(item.kind, item.withdrawn_at_utc is None, item.amount) for item in rows},
            {("BONUS", False, None), ("DIVIDEND", True, Decimal("5.5"))},
        )

    def test_unusable_or_conflicting_records_leave_prices_unconfirmed(self) -> None:
        for name, records in (
            ("malformed", [event("Bonus", "1-1")]),
            ("conflicting", [event("Bonus", "1:1"), event("Bonus", "2:1")]),
        ):
            with self.subTest(name):
                self.setUp()
                self.before_the_event()
                self.upstox.trade(EX_DATE, EX_DATE, "100")
                self.upstox.actions[ISIN_A] = list(records)
                self.job(12)
                self.job()
                self.assertEqual(self.states()["upstox_eod"], ("UNCLEAR", "RECORD"))
                found = self.series()
                self.assertEqual(found.adjustment_basis, "UNCONFIRMED")
                self.assertEqual(found.comparable_from, EX_DATE)
                self.assertEqual(self.closes(), {Decimal(200), Decimal(100)})

    def test_rights_issues_are_recorded_but_not_adjusted(self) -> None:
        self.before_the_event()
        self.upstox.trade(EX_DATE, EX_DATE, "130")
        self.upstox.actions[ISIN_A] = [event("Rights Issue", "1:1")]
        self.job(12)
        self.job()
        self.assertEqual(self.series().breaks, (EX_DATE,))
        self.assertEqual(self.states(), {})

    def test_a_moving_average_never_crosses_an_unadjusted_split(self) -> None:
        """REQ-028: no indicator value instead of a wrong one."""
        self.before_the_event()
        self.upstox.trade(EX_DATE, EX_DATE, "40")  # A 1:5 split that nobody recorded.
        self.job(12)
        self.job()

        def average(length: int) -> Decimal | None:
            usable = self.series().comparable_bars[-length:]
            if len(usable) < length:
                return None
            return sum((bar.close for bar in usable), Decimal(0)) / length

        self.assertIsNone(average(3))
        self.assertEqual(average(1), Decimal(40))

    def test_failures_while_reading_records(self) -> None:
        self.upstox.trade(date(2026, 2, 2), date(2026, 3, 9), "200")
        self.upstox.action_status = 400
        self.assertEqual(self.job(10), ("finished", 2, 0))
        self.assertEqual(self.series().adjustment_basis, "UNCONFIRMED")
        self.job()
        self.assertEqual(len(self.upstox.action_calls), 1)  # Once a day.
        self.upstox.action_status = 429
        self.assertEqual(self.job(11).outcome, "provider_busy")
        self.upstox.action_status = 200
        self.job(12)
        self.assertEqual(self.series().adjustment_basis, "SPLIT_BONUS_ADJUSTED")
        with self.factory() as session:
            messages = session.scalars(select(CorporateActionReadModel.error_message)).all()
        self.assertNotIn("synthetic-token", str(messages))

    def test_without_approval_nothing_is_asked_or_called_adjusted(self) -> None:
        with self.factory() as session:
            SourceRegistryService().revoke(session, "upstox_corporate_actions")
        self.before_the_event()
        self.assertEqual(self.upstox.action_calls, [])
        found = self.series()
        self.assertEqual((found.adjustment_basis, found.comparable_from), ("UNCONFIRMED", None))

    def test_an_empty_range(self) -> None:
        found = self.series(first=date(2026, 3, 30))
        self.assertEqual((found.bars, found.comparable_from), ((), None))

    # --- the owner's answers ---------------------------------------------------------------

    def unexplained_jump(self) -> None:
        self.before_the_event()
        self.upstox.trade(EX_DATE, EX_DATE, "40")
        self.job(12)
        self.job()

    def owner_split(self, **changes: object) -> OwnerActionRequest:
        return OwnerActionRequest.model_validate(
            {
                "instrument_id": self.share,
                "kind": "SPLIT",
                "ex_date": EX_DATE,
                "ratio": "2:10",
                "source_url": "https://example.com/notice",
                "reason": "Exchange notice",
                **changes,
            }
        )

    def test_the_owner_records_a_missing_split_and_takes_it_back(self) -> None:
        self.unexplained_jump()
        with self.factory() as session:
            added = corporate_actions.record_owner_action(
                session,
                self.owner_split(),
                SETTINGS,
                owner_user_id=self.owner_id,
                current=self.now(),
            )
        self.assertEqual((added.price_factor, added.recorded_by_owner), ("1/5", True))
        self.assertEqual(self.series().comparable_bars, ())  # Downloading again.
        self.job()
        self.assertSettled("40")
        with self.factory() as session:
            listed = corporate_actions.list_breaks(session, viewer_user_id=self.owner_id)
            self.assertEqual(listed.total, 0)
            corporate_actions.withdraw_owner_action(
                session,
                added.action_id,
                SETTINGS,
                owner_user_id=self.owner_id,
                current=self.now(),
            )
            listed = corporate_actions.list_breaks(session, viewer_user_id=self.owner_id)
            self.assertEqual([item.day for item in listed.items], [EX_DATE])
            with self.assertRaises(ConflictError):
                corporate_actions.withdraw_owner_action(
                    session,
                    added.action_id,
                    SETTINGS,
                    owner_user_id=self.owner_id,
                    current=self.now(),
                )
        self.assertEqual(self.series().breaks, (EX_DATE,))

    def test_the_owner_calls_a_jump_real_but_only_at_that_size(self) -> None:
        self.unexplained_jump()

        def answer(is_real: bool) -> None:
            with self.factory() as session:
                corporate_actions.answer_move(
                    session,
                    OwnerMoveRequest(
                        instrument_id=self.share,
                        day=EX_DATE,
                        is_real=is_real,
                        reason="Company results",
                    ),
                    owner_user_id=self.owner_id,
                    current=self.now(),
                )

        with self.assertRaises(NotFoundError):
            answer(False)
        answer(True)
        found = self.series()
        self.assertEqual((found.breaks, found.adjustment_basis), ((), "SPLIT_BONUS_ADJUSTED"))
        answer(False)
        self.assertEqual(self.series().breaks, (EX_DATE,))
        answer(True)
        with self.factory() as session:  # The correction below is a different jump.
            self.assertEqual(session.scalar(select(func.count(AuditEventModel.event_id))), 3)
        self.upstox.trade(EX_DATE, date(2026, 3, 12), "60")
        self.job(13)
        self.assertEqual(self.series().breaks, (EX_DATE,))

    def test_the_owner_settles_an_unclear_event_until_the_next_full_download(self) -> None:
        past = date(2026, 2, 25)
        self.upstox.trade(date(2026, 2, 2), date(2026, 2, 24), "100")
        self.upstox.trade(past, date(2026, 3, 9), "95")  # Between applied and missed.
        self.upstox.actions[ISIN_A] = [event("Bonus", "1:10", past)]
        self.job(10)
        self.assertEqual(self.states()["upstox_eod"], ("UNCLEAR", "GAP"))
        self.assertEqual(self.series().comparable_from, past)
        request = OwnerCheckRequest(
            instrument_id=self.share,
            ex_date=past,
            already_adjusted=True,
            source_url="https://example.com/notice",
            reason="Compared with the exchange",
        )
        with self.factory() as session:
            corporate_actions.settle_by_owner(
                session, request, owner_user_id=self.owner_id, current=self.now()
            )
        self.assertEqual(self.series().adjustment_basis, "SPLIT_BONUS_ADJUSTED")
        self.upstox.trade(date(2026, 3, 10), date(2026, 3, 10), "95")
        self.job(11)  # An ordinary download does not overrule the owner.
        self.assertEqual(self.states()["upstox_eod"], ("ADJUSTED", "OWNER"))
        with self.factory() as session:
            corporate_actions.request_refresh(
                session, self.share, "REWRITTEN", self.now(), ["upstox_eod"]
            )
            session.commit()
            with self.assertRaises(ConflictError):
                corporate_actions.settle_by_owner(
                    session, request, owner_user_id=self.owner_id, current=self.now()
                )
        self.job()
        self.assertEqual(self.states()["upstox_eod"], ("UNCLEAR", "GAP"))

    def test_another_user_sees_and_changes_nothing(self) -> None:
        self.unexplained_jump()
        other, moment = uuid4(), self.moment
        calls = (
            lambda s: corporate_actions.list_actions(
                s, self.share, viewer_user_id=other, current=moment
            ),
            lambda s: corporate_actions.list_breaks(s, viewer_user_id=other),
            lambda s: corporate_actions.record_owner_action(
                s, self.owner_split(), SETTINGS, owner_user_id=other, current=moment
            ),
            lambda s: corporate_actions.answer_move(
                s,
                OwnerMoveRequest(
                    instrument_id=self.share, day=EX_DATE, is_real=True, reason="Not mine"
                ),
                owner_user_id=other,
                current=moment,
            ),
        )
        for call in calls:
            with self.factory() as session, self.assertRaises(AuthorizationError):
                call(session)


class TestOnSqlite(Scenarios, unittest.TestCase):
    def setUp(self) -> None:
        self.factory = build_session_factory()
        self.owner_id = uuid4()
        with self.factory() as session:
            for source_id, tier in SOURCES.items():
                extra = {"fields_allowed": FIELDS} if "actions" in source_id else {}
                session.add(
                    source_row(
                        source_id,
                        freshness_tier=tier,
                        approval_status="APPROVED",
                        terms_checked_on=date(2026, 1, 5),
                        approved_at_utc=datetime(2026, 1, 5, tzinfo=UTC),
                        approved_by_user_id=self.owner_id,
                        **extra,
                    )
                )
            session.commit()
        self.prepare()


class TestOnPostgres(Scenarios, PostgresTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        self.owner_id = uuid4()
        with self.factory() as session:
            session.execute(
                text(
                    "TRUNCATE price_bars_eod, price_bars_intraday_15m, raw_price_payloads, "
                    "ingestion_runs, instruments, instrument_snapshots, audit_events CASCADE"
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
            for source_id in SOURCES:
                source = session.get_one(DataSourceModel, source_id)
                source.approval_status = "APPROVED"
                # The real pace of one request a second would only slow these tests down.
                source.rate_limits = [{"max_requests": 50, "per_seconds": 1}]
                source.terms_checked_on = date(2026, 1, 5)
                source.approved_at_utc = datetime(2026, 1, 5, tzinfo=UTC)
                source.approved_by_user_id = self.owner_id
            session.commit()
        self.prepare()


class TestApi(unittest.TestCase):
    """The endpoints are for admins, and for the source's approver among them."""

    def setUp(self) -> None:
        self.factory = build_session_factory()
        settings = Settings(
            environment="test",
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=SecretStr("test-only-jwt-secret-key-with-at-least-32-bytes"),
            allow_public_registration=True,
        )
        self.client = TestClient(create_app(settings=settings, session_factory=self.factory))
        self.users = []
        for email in ("owner@example.com", "member@example.com"):  # The first becomes admin.
            body = {"email": email, "display_name": "T", "password": "Correct-Horse-Battery-99"}
            made = self.client.post("/api/v1/accounts_ops/auth/register", json=body).json()
            token = made["tokens"]["access_token"]
            self.users.append((made["user"]["user_id"], {"Authorization": f"Bearer {token}"}))
        self.headers = self.users[0][1]

    def add_share(self) -> UUID:
        with self.factory() as session:
            for source_id, tier in SOURCES.items():
                session.add(
                    source_row(
                        source_id,
                        freshness_tier=tier,
                        approval_status="APPROVED",
                        terms_checked_on=date(2026, 1, 5),
                        approved_at_utc=datetime(2026, 1, 5, tzinfo=UTC),
                        approved_by_user_id=UUID(self.users[0][0]),
                    )
                )
            reconcile_snapshot(
                session, snapshot(date(2026, 1, 5), row("AAA", ISIN_A), tier=FreshnessTier.EOD)
            )
            session.commit()
            (item,) = InstrumentMasterService().search(session, limit=10).items
            return item.instrument_id

    def test_endpoints(self) -> None:
        share = self.add_share()
        url = "/api/v1/market_data/corporate-actions"
        body = {
            "instrument_id": str(share),
            "kind": "BONUS",
            "ex_date": "2026-03-11",
            "ratio": "1:1",
            "source_url": "https://example.com/notice",
            "reason": "Exchange notice",
        }
        for bad in (
            {"ratio": "1"},
            {"ratio": "0:1"},
            {"ex_date": "2999-01-01"},
            {"source_url": "http://example.com"},
            {"source_url": "javascript:alert(1)"},
            {"kind": "DIVIDEND"},
            {"extra": 1},
            {"reason": ""},
        ):
            with self.subTest(bad=bad):
                answer = self.client.post(url, json=body | bad, headers=self.headers)
                self.assertIn(answer.status_code, (400, 422), answer.text)
        added = self.client.post(url, json=body, headers=self.headers)
        self.assertEqual(added.status_code, 201, added.text)
        listed = self.client.get(f"{url}/{share}", headers=self.headers).json()
        self.assertEqual([item["price_factor"] for item in listed["actions"]], ["1/2"])
        self.assertEqual(
            self.client.get(f"{url}/price-breaks", headers=self.headers).json()["total"], 0
        )
        withdrawn = self.client.post(
            f"{url}/{added.json()['action_id']}/withdraw", headers=self.headers
        )
        self.assertIsNotNone(withdrawn.json()["withdrawn_at"])
        missing = {"instrument_id": str(share), "reason": "No such jump"}
        for path, extra in (
            ("price-breaks/answers", {"day": "2026-03-11", "is_real": True}),
            (
                "checks",
                {
                    "ex_date": "2026-03-11",
                    "already_adjusted": True,
                    "source_url": "https://example.com/notice",
                },
            ),
        ):
            answer = self.client.post(f"{url}/{path}", json=missing | extra, headers=self.headers)
            self.assertEqual(answer.status_code, 404, answer.text)

    def test_only_admins(self) -> None:
        share = self.add_share()
        url = f"/api/v1/market_data/corporate-actions/{share}"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.get(url, headers=self.users[1][1]).status_code, 403)


if __name__ == "__main__":
    unittest.main()
