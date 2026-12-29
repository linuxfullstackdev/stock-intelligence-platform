"""Upstox historical-candle adapter (SIP-22 / C2). Completed trading days only.

Upstox does not state whether same-day candles are live or delayed, so today is refused. A test
on 2026-12-29 showed prices already adjusted for four known splits and bonuses, but Upstox does
not document it, so bars stay marked UNCONFIRMED until C4 settles the basis.
"""

import json
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from time import sleep as real_sleep
from typing import Any, NoReturn

import httpx
from pydantic import SecretStr

from sip_platform.domains.market_data.adapters.base import RawResponse
from sip_platform.domains.market_data.adapters.rate_limit import RateLimiter
from sip_platform.domains.market_data.contracts import (
    ApprovalStatus,
    BarRequest,
    DataSourceContract,
    DataSourceLicenceContract,
    MarketBarContract,
)
from sip_platform.domains.market_data.errors import (
    ProviderBusyError,
    ProviderError,
    SourceNotApprovedError,
)
from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp
from sip_platform.shared_finance.timezones import IST_ZONE, to_ist

_BASE_URL = "https://api.upstox.com/v3/historical-candle"
_ADJUSTMENT_BASIS = "UNCONFIRMED"
_PRICE_FIELDS = ("open", "high", "low", "close")
_MAX_ATTEMPTS = 3
_LONGEST_WAIT_SECONDS = 10  # A provider asking for a longer pause is left alone.
# timeframe -> (feed tier, URL unit, URL interval, first date served, days per request).
# Upstox allows one month and one decade per request; both spans here stay below that.
_FEEDS = {
    "15m": (FreshnessTier.DELAYED_15M, "minutes", "15", date(2022, 1, 1), 28),
    "1d": (FreshnessTier.EOD, "days", "1", date(2000, 1, 1), 3650),
}


class UpstoxClient:
    """One approved feed: checks approval before every request, waits its turn and retries."""

    required_fields = frozenset((*_PRICE_FIELDS, "volume"))

    def __init__(
        self,
        load_source: Callable[[], DataSourceContract],
        token: SecretStr,
        client: httpx.Client,
        limiter: RateLimiter,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
        sleep: Callable[[float], None] = real_sleep,
    ) -> None:
        """Take a loader, not a source, so a revocation stops an adapter already in use."""
        if not token.get_secret_value().strip():
            raise ProviderError("The Upstox Analytics Token is not configured.")
        self._load_source = load_source
        self._token = token
        self._client = client
        self._limiter = limiter
        self._now = now
        self._sleep = sleep
        self._usable_source()

    def _usable_source(self) -> DataSourceContract:
        source = self._load_source()
        if source.approval_status is not ApprovalStatus.APPROVED:
            raise SourceNotApprovedError(f"Source {source.source_id} is not approved.")
        if source.provider_id != "upstox":
            raise ProviderError(f"Source {source.source_id} is not an Upstox feed.")
        if not set(source.fields_allowed) >= self.required_fields:
            raise ProviderError(f"Source {source.source_id} does not allow all needed fields.")
        return source

    def _get(self, url: str) -> str:
        """Call Upstox, retrying only temporary failures. Errors never include the token."""
        problem = ""
        asked_wait = 0
        for attempt in range(_MAX_ATTEMPTS):
            if attempt:
                self._sleep(float(max(2**attempt, asked_wait)))
            self._limiter.acquire()
            self._usable_source()  # Waiting can take minutes, so check approval last.
            try:
                response = self._client.get(
                    url,
                    headers={
                        "Accept": "application/json",
                        "Authorization": f"Bearer {self._token.get_secret_value()}",
                    },
                    timeout=30.0,
                    follow_redirects=False,
                )
            except httpx.TransportError as exc:
                problem = type(exc).__name__
                continue
            if response.status_code == httpx.codes.OK:
                return response.text
            problem = f"HTTP {response.status_code}"
            asked_wait = _asked_wait(response)
            if asked_wait > _LONGEST_WAIT_SECONDS or (
                response.status_code == 429 and attempt == _MAX_ATTEMPTS - 1
            ):
                raise ProviderBusyError(f"Upstox is refusing requests for now: {problem}.")
            if response.status_code != 429 and response.status_code < 500:
                break
        raise ProviderError(f"Upstox request failed: {problem}.")


class UpstoxHistoricalAdapter(UpstoxClient):
    """Fetch and validate Upstox candles for one approved feed."""

    def source_metadata(self) -> DataSourceLicenceContract:
        return self._usable_source()

    def fetch_bars(self, request: BarRequest) -> tuple[MarketBarContract, ...]:
        """Download and parse in one step, for callers that do not store raw responses."""
        return tuple(bar for raw in self.download(request) for bar in self.parse(raw, request))

    def download(self, request: BarRequest) -> Iterator[RawResponse]:
        source = self._usable_source()
        tier, unit, interval, first_date, span_days = _FEEDS[request.timeframe]
        if tier is not source.freshness_tier:
            raise ProviderError(
                f"Source {source.source_id} does not serve {request.timeframe} bars."
            )
        if request.from_date < first_date:
            raise ProviderError(f"Upstox serves {request.timeframe} bars from {first_date}.")
        if request.to_date >= to_ist(self._now()).date():
            raise ProviderError("Only completed trading days can be fetched.")
        for start, end in _split(request.from_date, request.to_date, span_days):
            path = f"/NSE_EQ%7C{request.isin}/{unit}/{interval}/{end}/{start}"
            body = self._get(_BASE_URL + path)
            yield RawResponse(path, start, end, body, self._now())

    def parse(self, raw: RawResponse, request: BarRequest) -> tuple[MarketBarContract, ...]:
        source = self._usable_source()
        bars: dict[datetime, MarketBarContract] = {}
        for candle in _read_candles(raw.body):
            bar = _to_bar(candle, request, source, raw.fetched_at)
            if not raw.from_date <= to_ist(bar.bar_timestamp).date() <= raw.to_date:
                _reject("a candle is outside the requested dates")
            known = bars.get(bar.bar_timestamp)
            if known is not None:
                # Upstox sends some days twice: the real candle and one without any trades.
                if request.timeframe != "1d" or (known.volume > 0) == (bar.volume > 0):
                    _reject("a candle is repeated")
                bar = max(known, bar, key=lambda item: item.volume)
            bars[bar.bar_timestamp] = bar
        if request.timeframe == "15m":
            _check_spacing(bars)
        return tuple(bars[stamp] for stamp in sorted(bars))


def _asked_wait(response: httpx.Response) -> int:
    """Seconds the provider asks us to wait. A date instead of seconds counts as too long."""
    wait = response.headers.get("Retry-After")
    if wait is None or response.status_code not in (429, 503):
        return 0
    return int(wait) if wait.isdecimal() else _LONGEST_WAIT_SECONDS + 1


def _to_bar(
    candle: Any, request: BarRequest, source: DataSourceContract, fetched_at: datetime
) -> MarketBarContract:
    # Order: timestamp, open, high, low, close, volume, open interest (not used).
    if not isinstance(candle, list) or len(candle) < 6:
        _reject("a candle has missing values")
    try:
        stamp = datetime.fromisoformat(candle[0])
    except (TypeError, ValueError):
        _reject("a candle timestamp is not valid")
    if stamp.tzinfo is None:
        _reject("a candle timestamp has no timezone")
    local = to_ist(stamp).time()
    daily = request.timeframe == "1d"
    aligned = (
        local.second == 0
        and local.microsecond == 0
        # Older daily candles carry the time trading opened. A special session can start at, say,
        # 14:20, which moves its 15-minute candles off the quarter hour (see _check_spacing).
        and (daily or local.minute % 5 == 0)
    )
    if not aligned:
        _reject(f"a candle time does not fit {request.timeframe} bars")
    # A daily bar stands for the whole day, whatever time Upstox stamps on it.
    start = datetime.combine(to_ist(stamp).date(), time(0), IST_ZONE) if daily else stamp
    if any(not isinstance(value, Decimal) for value in candle[1:6]):
        _reject("a candle has a value that is not a number")
    opened, high, low, close, volume = candle[1:6]
    if min(opened, high, low, close) <= 0:
        _reject("a price is zero or negative")
    if high < max(opened, low, close) or low > min(opened, close):
        _reject("high and low do not contain the other prices")
    if volume < 0 or volume != volume.to_integral_value():
        _reject("a volume is negative or not whole")
    return MarketBarContract(
        instrument_id=request.instrument_id,
        bar_timestamp=start.astimezone(UTC),
        timeframe=request.timeframe,
        open=opened,
        high=high,
        low=low,
        close=close,
        volume=int(volume),
        provenance=ProvenanceStamp(
            source_id=source.source_id,
            freshness_tier=source.freshness_tier,
            source_timestamp=stamp.astimezone(UTC),
            ingestion_timestamp=fetched_at,
            adjustment_basis=_ADJUSTMENT_BASIS,
        ),
    )


def _check_spacing(stamps: Iterable[datetime]) -> None:
    """Within one day, 15-minute candles must start a multiple of 15 minutes apart."""
    offsets: dict[date, int] = {}
    for stamp in stamps:
        local = to_ist(stamp)
        if offsets.setdefault(local.date(), local.minute % 15) != local.minute % 15:
            _reject("candles of one day are not 15 minutes apart")


def _reject(reason: str) -> NoReturn:
    raise ProviderError(f"Upstox returned unusable data: {reason}.")


def _split(start: date, end: date, span_days: int) -> Iterator[tuple[date, date]]:
    while start <= end:
        stop = min(start + timedelta(days=span_days - 1), end)
        yield start, stop
        start = stop + timedelta(days=1)


def _read_candles(body: str) -> list[Any]:
    """Parse numbers straight to Decimal so prices never pass through float."""
    try:
        payload = json.loads(
            body,
            parse_float=Decimal,
            parse_int=Decimal,
            parse_constant=lambda _name: _reject("a number is not finite"),
        )
    except ValueError:
        _reject("the response is not valid JSON")
    if not isinstance(payload, dict) or payload.get("status") != "success":
        _reject("the response does not report success")
    data = payload.get("data")
    candles = data.get("candles") if isinstance(data, dict) else None
    if not isinstance(candles, list):
        _reject("the response has no candle list")
    return candles
