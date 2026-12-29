"""Upstox adapter tests (SIP-22 / C2). All candles are SYNTHETIC; nothing calls the network."""

import json
import unittest
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import httpx
from pydantic import SecretStr, ValidationError

from sip_platform.domains.market_data.adapters.rate_limit import RateLimiter
from sip_platform.domains.market_data.adapters.upstox import UpstoxHistoricalAdapter
from sip_platform.domains.market_data.contracts import (
    ApprovalStatus,
    BarRequest,
    DataSourceContract,
    RateLimit,
)
from sip_platform.domains.market_data.errors import (
    ProviderBusyError,
    ProviderError,
    SourceNotApprovedError,
)
from sip_platform.shared_finance.provenance import FreshnessTier
from tests.source_fixtures import upstox_source

_TOKEN = "synthetic-token-never-real"
_ID = UUID("00000000-0000-0000-0000-000000000001")
_NOW = datetime(2026, 1, 9, 6, 0, tzinfo=UTC)  # 11:30 IST on 9 January
_GOOD = '["2026-01-05T00:00:00+05:30", 100.10, 101.25, 99.95, 100.7, 1200, 0]'
Handler = Callable[[httpx.Request], httpx.Response]


def _body(*candles: str) -> str:
    return f'{{"status": "success", "data": {{"candles": [{", ".join(candles)}]}}}}'


def _request(
    first: date = date(2026, 1, 5), last: date = date(2026, 1, 8), timeframe: str = "1d"
) -> BarRequest:
    return BarRequest.model_validate(
        {
            "instrument_id": _ID,
            "isin": "INE000A01004",
            "timeframe": timeframe,
            "from_date": first,
            "to_date": last,
        }
    )


class FakeClock:
    """Time that moves only when something sleeps."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class TestRateLimiter(unittest.TestCase):
    """Every published window must hold at the same time."""

    def test_all_windows_are_respected(self) -> None:
        clock = FakeClock()
        limits = [
            RateLimit(max_requests=2, per_seconds=1),
            RateLimit(max_requests=3, per_seconds=60),
        ]
        limiter = RateLimiter(limits, clock=clock, sleep=clock.sleep)
        sent = []
        for _ in range(5):
            limiter.acquire()
            sent.append(clock.now)
        # Two at once, a third after 1 s, then the 60 s window frees slots at 60 s (two sent at 0).
        self.assertEqual(sent, [0.0, 0.0, 1.0, 60.0, 60.0])

    def test_published_upstox_limits_hold_together(self) -> None:
        clock = FakeClock()
        limits = [
            RateLimit(max_requests=50, per_seconds=1),
            RateLimit(max_requests=500, per_seconds=60),
            RateLimit(max_requests=2000, per_seconds=1800),
        ]
        limiter = RateLimiter(limits, clock=clock, sleep=clock.sleep)
        sent = []
        for _ in range(4100):
            limiter.acquire()
            sent.append(clock.now)
        # Any N+1 consecutive requests must span at least the window that allows N.
        for limit in limits:
            n = limit.max_requests
            spans = [sent[i + n] - sent[i] for i in range(len(sent) - n)]
            self.assertGreaterEqual(min(spans), limit.per_seconds)
        self.assertEqual(sent[2000], 1800.0)

    def test_threads_sharing_a_limiter_stay_inside_the_window(self) -> None:
        clock = FakeClock()
        limiter = RateLimiter(
            [RateLimit(max_requests=5, per_seconds=1)], clock=clock, sleep=clock.sleep
        )
        with ThreadPoolExecutor(max_workers=8) as pool:
            for future in [pool.submit(limiter.acquire) for _ in range(40)]:
                future.result()
        # 40 requests at 5 per second need 8 batches: at 0, 1, ... 7 seconds.
        self.assertEqual(clock.now, 7.0)

    def test_missing_limits_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            RateLimiter([])


class TestUpstoxAdapter(unittest.TestCase):
    """Normal, boundary, invalid-data and failure behaviour."""

    def setUp(self) -> None:
        self.calls: list[httpx.Request] = []
        self.clock = FakeClock()

    def _adapter(
        self,
        handler: Handler | None = None,
        source: DataSourceContract | None = None,
        token: str = _TOKEN,
    ) -> UpstoxHistoricalAdapter:
        def record(request: httpx.Request) -> httpx.Response:
            self.calls.append(request)
            return handler(request) if handler else httpx.Response(200, text=_body(_GOOD))

        source = source or upstox_source()
        loaded = source
        return UpstoxHistoricalAdapter(
            lambda: loaded,
            SecretStr(token),
            httpx.Client(transport=httpx.MockTransport(record)),
            RateLimiter(source.rate_limits, clock=self.clock, sleep=self.clock.sleep),
            now=lambda: _NOW,
            sleep=self.clock.sleep,
        )

    def _fetch_text(self, text: str) -> None:
        self._adapter(lambda _: httpx.Response(200, text=text)).fetch_bars(_request())

    def test_daily_bars_are_exact_sorted_and_traceable(self) -> None:
        later = '["2026-01-06T00:00:00+05:30", 100.7, 102, 100.7, 101, 0, 0]'
        bars = self._adapter(lambda _: httpx.Response(200, text=_body(later, _GOOD))).fetch_bars(
            _request()
        )
        self.assertEqual(
            str(self.calls[0].url),
            "https://api.upstox.com/v3/historical-candle/NSE_EQ%7CINE000A01004/days/1/"
            "2026-01-08/2026-01-05",
        )
        self.assertEqual(self.calls[0].headers["Authorization"], f"Bearer {_TOKEN}")
        first = bars[0]
        self.assertEqual(
            (first.open, first.high, first.low, first.close, first.volume),
            (Decimal("100.10"), Decimal("101.25"), Decimal("99.95"), Decimal("100.7"), 1200),
        )
        # Midnight IST on 5 January is 18:30 UTC on 4 January.
        self.assertEqual(first.bar_timestamp, datetime(2026, 1, 4, 18, 30, tzinfo=UTC))
        self.assertLess(first.bar_timestamp, bars[1].bar_timestamp)
        stamp = first.provenance
        self.assertEqual(
            (stamp.source_id, stamp.freshness_tier, stamp.adjustment_basis),
            ("upstox_eod", FreshnessTier.EOD, "UNCONFIRMED"),
        )
        self.assertEqual(stamp.ingestion_timestamp, _NOW)

    def test_long_ranges_are_split_without_gaps_or_overlap(self) -> None:
        source = upstox_source(source_id="upstox_15m", freshness_tier=FreshnessTier.DELAYED_15M)
        adapter = self._adapter(lambda _: httpx.Response(200, text=_body()), source)
        bars = adapter.fetch_bars(_request(date(2025, 11, 1), date(2026, 1, 8), "15m"))
        self.assertEqual(bars, ())
        spans = [tuple(str(call.url).split("/")[-2:]) for call in self.calls]
        # 28-day pieces from 1 November: 1-28 Nov, 29 Nov-26 Dec, 27 Dec-8 Jan.
        self.assertEqual(
            spans,
            [
                ("2025-11-28", "2025-11-01"),
                ("2025-12-26", "2025-11-29"),
                ("2026-01-08", "2025-12-27"),
            ],
        )
        self.assertIn("/minutes/15/", str(self.calls[0].url))

    def test_today_early_history_and_wrong_feed_are_refused_without_a_call(self) -> None:
        adapter = self._adapter()
        for request in (
            _request(last=date(2026, 1, 9)),
            _request(first=date(1999, 12, 31)),
            _request(timeframe="15m"),
        ):
            with self.assertRaises(ProviderError):
                adapter.fetch_bars(request)
        self.assertEqual(self.calls, [])

    def test_day_ends_at_midnight_in_india(self) -> None:
        adapter = self._adapter(lambda _: httpx.Response(200, text=_body()))
        adapter._now = lambda: datetime(2026, 1, 8, 18, 29, tzinfo=UTC)  # 23:59 IST, 8 January
        with self.assertRaises(ProviderError):
            adapter.fetch_bars(_request())
        adapter._now = lambda: datetime(2026, 1, 8, 18, 30, tzinfo=UTC)  # 00:00 IST, 9 January
        self.assertEqual(adapter.fetch_bars(_request()), ())

    def test_unapproved_or_misconfigured_source_cannot_be_used(self) -> None:
        for status in (ApprovalStatus.PENDING, ApprovalStatus.REVOKED):
            with self.assertRaises(SourceNotApprovedError):
                self._adapter(source=upstox_source(approval_status=status))
        for source in (
            upstox_source(provider_id="nse"),
            upstox_source(fields_allowed=("open", "close")),
        ):
            with self.assertRaises(ProviderError):
                self._adapter(source=source)
        with self.assertRaises(ProviderError):
            self._adapter(token=" ")

    def test_unusable_data_is_rejected_whole(self) -> None:
        stamp = '"2026-01-05T00:00:00+05:30"'
        bad = {
            "high below close": f"[{stamp}, 100, 100, 99, 101, 5, 0]",
            "low above open": f"[{stamp}, 100, 103, 101, 102, 5, 0]",
            "zero price": f"[{stamp}, 100, 101, 0, 100, 5, 0]",
            "missing price": f"[{stamp}, null, 101, 99, 100, 5, 0]",
            "text price": f'[{stamp}, "100", 101, 99, 100, 5, 0]',
            "true price": f"[{stamp}, true, 101, 99, 100, 5, 0]",
            "not finite": f"[{stamp}, NaN, 101, 99, 100, 5, 0]",
            "negative volume": f"[{stamp}, 100, 101, 99, 100, -5, 0]",
            "part volume": f"[{stamp}, 100, 101, 99, 100, 5.5, 0]",
            "no timezone": '["2026-01-05T00:00:00", 100, 101, 99, 100, 5, 0]',
            "bad timestamp": '["yesterday", 100, 101, 99, 100, 5, 0]',
            "outside dates": '["2026-01-04T00:00:00+05:30", 100, 101, 99, 100, 5, 0]',
            "short": f"[{stamp}, 100, 101]",
        }
        for name, candle in bad.items():
            with self.subTest(name), self.assertRaises(ProviderError):
                self._fetch_text(_body(_GOOD.replace("01-05", "01-06"), candle))
        for body in (
            _body(_GOOD, _GOOD),
            "not json",
            "[]",
            '{"status": "error"}',
            '{"status": "success", "data": null}',
        ):
            with self.subTest(body), self.assertRaises(ProviderError):
                self._fetch_text(body)

    def test_bar_times_must_match_the_timeframe(self) -> None:
        intraday = upstox_source(source_id="upstox_15m", freshness_tier=FreshnessTier.DELAYED_15M)
        for source, timeframe, clock_time, allowed in (
            (intraday, "15m", "09:15:00", True),
            (intraday, "15m", "18:15:00", True),  # Special sessions run outside normal hours.
            (intraday, "15m", "09:07:00", False),
            (intraday, "15m", "09:15:30", False),
            (upstox_source(), "1d", "00:00:00", True),
            (intraday, "15m", "14:20:00", True),  # The session of 8 November 2026 began here.
            (upstox_source(), "1d", "09:15:00", True),  # How Upstox stamps some older days.
            (upstox_source(), "1d", "09:51:00", True),
            (upstox_source(), "1d", "09:15:30", False),
        ):
            body = _body(_GOOD.replace("00:00:00", clock_time))
            adapter = self._adapter(lambda _, b=body: httpx.Response(200, text=b), source)
            with self.subTest(timeframe=timeframe, time=clock_time):
                if allowed:
                    self.assertEqual(len(adapter.fetch_bars(_request(timeframe=timeframe))), 1)
                else:
                    with self.assertRaises(ProviderError):
                        adapter.fetch_bars(_request(timeframe=timeframe))

    def test_daily_bar_stands_for_the_day_whatever_time_is_stamped(self) -> None:
        opened = _GOOD.replace("00:00:00", "09:15:00")
        adapter = self._adapter(lambda _: httpx.Response(200, text=_body(opened)))
        (bar,) = adapter.fetch_bars(_request())
        # Midnight IST on 5 January is 18:30 UTC on 4 January; 09:15 IST is 03:45 UTC.
        self.assertEqual(bar.bar_timestamp, datetime(2026, 1, 4, 18, 30, tzinfo=UTC))
        self.assertEqual(bar.provenance.source_timestamp, datetime(2026, 1, 5, 3, 45, tzinfo=UTC))
        with self.assertRaises(ProviderError):  # The same day twice, under two times.
            self._fetch_text(_body(_GOOD, opened))

    def test_15_minute_candles_of_one_day_share_one_spacing(self) -> None:
        source = upstox_source(source_id="upstox_15m", freshness_tier=FreshnessTier.DELAYED_15M)

        def fetch(*stamps: str) -> int:
            text = _body(*(_GOOD.replace("05T00:00:00", stamp) for stamp in stamps))
            adapter = self._adapter(lambda _: httpx.Response(200, text=text), source)
            return len(adapter.fetch_bars(_request(timeframe="15m")))

        # An off-quarter session is fine, also next to a normal day.
        self.assertEqual(fetch("05T14:20:00", "05T14:35:00", "05T15:20:00", "06T09:15:00"), 4)
        with self.assertRaises(ProviderError):
            fetch("05T09:15:00", "05T09:35:00")

    def test_temporary_failures_are_retried_and_others_are_not(self) -> None:
        replies = [httpx.Response(429), httpx.Response(503), httpx.Response(200, text=_body(_GOOD))]
        self.assertEqual(len(self._adapter(lambda _: replies.pop(0)).fetch_bars(_request())), 1)
        self.assertEqual(self.clock.sleeps, [2.0, 4.0])
        for status, expected_calls in ((401, 1), (404, 1), (302, 1), (429, 3), (500, 3)):
            self.calls.clear()
            with self.subTest(status), self.assertRaises(ProviderError):
                self._adapter(lambda _, s=status: httpx.Response(s)).fetch_bars(_request())
            self.assertEqual(len(self.calls), expected_calls)

    def test_a_long_block_is_respected_at_once(self) -> None:
        for wait, expected_calls in (("600", 1), ("Tue, 29 Dec 2026 04:00:00 GMT", 1), ("5", 3)):
            self.calls.clear()
            reply = httpx.Response(429, headers={"Retry-After": wait})
            with self.subTest(wait), self.assertRaises(ProviderBusyError):
                self._adapter(lambda _, r=reply: r).fetch_bars(_request())
            self.assertEqual(len(self.calls), expected_calls)
        # The last case waits the 5 seconds asked for, not the usual 2 and 4.
        self.assertEqual(self.clock.sleeps, [5.0, 5.0])

    def test_a_day_sent_twice_keeps_the_candle_with_trades(self) -> None:
        empty = '["2026-01-05T09:15:00+05:30", 900, 900, 900, 900, 0, 0]'
        for candles in ((_GOOD, empty), (empty, _GOOD)):
            adapter = self._adapter(lambda _, c=candles: httpx.Response(200, text=_body(*c)))
            (bar,) = adapter.fetch_bars(_request())
            self.assertEqual((bar.close, bar.volume), (Decimal("100.7"), 1200))
        with self.assertRaises(ProviderError):  # Two empty candles: neither can be trusted.
            self._fetch_text(_body(empty, empty.replace("900", "901")))

    def test_errors_never_contain_the_token(self) -> None:
        def fail(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError(f"failed with {_TOKEN}", request=request)

        adapter = self._adapter(fail)
        with self.assertRaises(ProviderError) as caught:
            adapter.fetch_bars(_request())
        self.assertNotIn(_TOKEN, str(caught.exception))
        self.assertNotIn(_TOKEN, json.dumps(vars(adapter), default=repr))

    def test_request_rejects_reversed_dates_and_bad_isin(self) -> None:
        with self.assertRaises(ValidationError):
            _request(date(2026, 1, 8), date(2026, 1, 5))
        with self.assertRaises(ValidationError):
            BarRequest.model_validate({**_request().model_dump(), "isin": "../../other"})


if __name__ == "__main__":
    unittest.main()
