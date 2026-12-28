"""Upstox historical-candle adapter (SIP-22 / C2). Completed trading days only.

Upstox does not state whether same-day candles are live or delayed, nor whether prices are
adjusted for splits and bonuses. So today is refused, and bars are marked UNCONFIRMED.
"""

import json
from collections.abc import Callable, Iterator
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
from sip_platform.domains.market_data.errors import ProviderError, SourceNotApprovedError
from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp
from sip_platform.shared_finance.timezones import to_ist

_BASE_URL = "https://api.upstox.com/v3/historical-candle"
_ADJUSTMENT_BASIS = "UNCONFIRMED"
_PRICE_FIELDS = ("open", "high", "low", "close")
_REQUIRED_FIELDS = frozenset((*_PRICE_FIELDS, "volume"))
_MAX_ATTEMPTS = 3
# timeframe -> (feed tier, URL unit, URL interval, first date served, days per request).
# Upstox allows one month and one decade per request; both spans here stay below that.
_FEEDS = {
    "15m": (FreshnessTier.DELAYED_15M, "minutes", "15", date(2022, 1, 1), 28),
    "1d": (FreshnessTier.EOD, "days", "1", date(2000, 1, 1), 3650),
}


class UpstoxHistoricalAdapter:
    """Fetch and validate Upstox candles for one approved feed."""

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
        if not set(source.fields_allowed) >= _REQUIRED_FIELDS:
            raise ProviderError(f"Source {source.source_id} does not allow all OHLCV fields.")
        return source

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
            if bar.bar_timestamp in bars:
                _reject("a candle is repeated")
            bars[bar.bar_timestamp] = bar
        return tuple(bars[stamp] for stamp in sorted(bars))

    def _get(self, url: str) -> str:
        """Call Upstox, retrying only temporary failures. Errors never include the token."""
        problem = ""
        for attempt in range(_MAX_ATTEMPTS):
            if attempt:
                self._sleep(float(2**attempt))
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
            if response.status_code != 429 and response.status_code < 500:
                break
        raise ProviderError(f"Upstox request failed: {problem}.")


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
    aligned = (
        local == time(0)
        if request.timeframe == "1d"
        else local.minute % 15 == 0 and local.second == 0 and local.microsecond == 0
    )
    if not aligned:
        _reject(f"a candle time does not fit {request.timeframe} bars")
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
        bar_timestamp=stamp.astimezone(UTC),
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
