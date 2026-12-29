"""Latest prices from Upstox's bulk quote request (SIP-66 / C7)."""

import json
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sip_platform.domains.market_data.adapters.base import Quote, QuoteBatch
from sip_platform.domains.market_data.adapters.upstox import UpstoxClient
from sip_platform.domains.market_data.errors import ProviderError
from sip_platform.shared_finance.timezones import to_ist

_URL = "https://api.upstox.com/v2/market-quote/quotes?instrument_key="
_PER_REQUEST = 500  # Upstox's published maximum.
_FIRST_YEAR = 2000  # A security that never traded carries a last trade in 1980.
_CLOCK_TOLERANCE_SECONDS = 60


class UpstoxQuotesAdapter(UpstoxClient):
    """Ask for many securities at once. One bad quote never hides the others."""

    required_fields = frozenset({"last_price", "open", "high", "low", "volume"})

    def fetch(self, isins: Sequence[str]) -> Iterator[QuoteBatch]:
        for start in range(0, len(isins), _PER_REQUEST):
            asked = isins[start : start + _PER_REQUEST]
            body = self._get(_URL + ",".join(f"NSE_EQ%7C{isin}" for isin in asked))
            yield _read(body, asked, self._now())


def _read(body: str, asked: Sequence[str], fetched_at: datetime) -> QuoteBatch:
    try:
        payload = json.loads(body, parse_float=Decimal, parse_int=Decimal)
    except ValueError:
        raise ProviderError("Upstox returned quotes that are not valid JSON.") from None
    if not isinstance(payload, dict) or payload.get("status") != "success":
        raise ProviderError("Upstox did not report success for the quotes.")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ProviderError("Upstox returned no quotes.")
    sent = {item.get("instrument_token"): item for item in data.values() if isinstance(item, dict)}
    quotes: dict[str, Quote] = {}
    not_priced = rejected = 0
    for isin in asked:
        item = sent.get(f"NSE_EQ|{isin}")
        if item is None:
            not_priced += 1
            continue
        try:
            quote = _to_quote(item, fetched_at)
        except (ArithmeticError, KeyError, OSError, OverflowError, TypeError, ValueError):
            rejected += 1
            continue
        if quote is None:
            not_priced += 1
        else:
            quotes[isin] = quote
    return QuoteBatch(quotes, not_priced, rejected)


def _to_quote(item: dict[str, Any], fetched_at: datetime) -> Quote | None:
    """Return None for a security that never traded. Raise ValueError for unusable figures."""
    traded_at = datetime.fromtimestamp(int(item["last_trade_time"]) / 1000, tz=UTC)
    if traded_at.year < _FIRST_YEAR:
        return None
    if (traded_at - fetched_at).total_seconds() > _CLOCK_TOLERANCE_SECONDS:
        raise ValueError("The last trade is in the future.")
    price = _positive(item["last_price"])
    trade_date = to_ist(traded_at).date()
    if trade_date != to_ist(fetched_at).date():
        # Upstox repeats the last price as the day's figures. That is no trading, so leave it out.
        return Quote(price, traded_at, trade_date, None, None, None, None, fetched_at)
    day = item["ohlc"]
    opened, high, low = (_positive(day[name]) for name in ("open", "high", "low"))
    volume = item["volume"]
    # The last price may be just outside high and low: Upstox updates those a moment later.
    if not low <= opened <= high:
        raise ValueError("High and low do not contain the opening price.")
    if not isinstance(volume, Decimal) or volume < 0 or volume != volume.to_integral_value():
        raise ValueError("The volume is negative or not whole.")
    return Quote(price, traded_at, trade_date, opened, high, low, int(volume), fetched_at)


def _positive(value: Any) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
        raise ValueError("A price is missing, zero or negative.")
    return value
