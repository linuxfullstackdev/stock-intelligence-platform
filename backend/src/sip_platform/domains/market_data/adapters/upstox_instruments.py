"""Upstox daily NSE instruments file (SIP-65 / C6): shares, ETFs, REITs and InvITs only.

Upstox gives no field for the kind of security. It is decided from the NSE series and the ISIN
together, and a row where they do not agree is skipped and counted, never guessed.
"""

import json
import zlib
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, NamedTuple

import httpx
from pydantic import ValidationError

from sip_platform.domains.instruments.contracts import (
    InstrumentSnapshot,
    InstrumentSnapshotRow,
    SecurityType,
)
from sip_platform.domains.market_data.adapters.rate_limit import RateLimiter
from sip_platform.domains.market_data.contracts import DataSourceContract
from sip_platform.domains.market_data.errors import ProviderBusyError, ProviderError
from sip_platform.shared_finance.provenance import ProvenanceStamp
from sip_platform.shared_finance.timezones import to_ist

_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
# Both limits keep reading the file inside the ingestion container's 512 MB.
_MAX_BYTES = 120 * 1024 * 1024
_MAX_ROWS = 50_000
_OTHER_SEGMENT = object()
_FIELDS = frozenset({"isin", "symbol", "name", "series"})
# NSE's published series: rolling and trade-for-trade shares, then the SME platform.
_SHARE_SERIES = frozenset({"EQ", "BE", "BZ", "SM", "ST", "SZ"})
_ETF_SERIES = frozenset({"EQ", "BE", "BZ"})
_TRUST_SERIES = {"IV": "23", "ID": "23", "RR": "25", "RT": "25"}  # InvITs, then REITs.


class SecurityList(NamedTuple):
    """The usable rows, and how many rows were left out by series."""

    snapshot: InstrumentSnapshot
    skipped: dict[str, int]


class UpstoxInstrumentsAdapter:
    """Download and read the file. It needs no login, so the API token is never sent."""

    def __init__(
        self,
        load_source: Callable[[], DataSourceContract],
        client: httpx.Client,
        limiter: RateLimiter,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
    ) -> None:
        self._load_source = load_source
        self._client = client
        self._limiter = limiter
        self._now = now

    def fetch(self) -> SecurityList:
        self._limiter.acquire()
        source = self._load_source()  # Raises unless approved; checked just before the request.
        if not set(source.fields_allowed) >= _FIELDS:
            raise ProviderError(f"Source {source.source_id} does not allow the needed fields.")
        content, last_modified = self._download()
        fetched_at = self._now()
        published_at = _published_at(last_modified, fetched_at)
        rows, skipped = _read_rows(_unpack(content))
        if not rows:
            raise ProviderError("The Upstox file has no usable securities.")
        snapshot = InstrumentSnapshot(
            exchange="NSE",
            as_of=to_ist(published_at).date(),
            provenance=ProvenanceStamp(
                source_id=source.source_id,
                freshness_tier=source.freshness_tier,
                source_timestamp=published_at,
                ingestion_timestamp=fetched_at,
            ),
            rows=tuple(rows),
        )
        return SecurityList(snapshot, dict(skipped))

    def _download(self) -> tuple[bytes, str | None]:
        """Read in pieces, so an oversized response is dropped before it fills the memory."""
        content = bytearray()
        try:
            with self._client.stream("GET", _URL, timeout=60.0, follow_redirects=False) as reply:
                if reply.status_code == 429 or (
                    reply.status_code == 503 and "Retry-After" in reply.headers
                ):
                    raise ProviderBusyError("Upstox is refusing requests for now.")
                if reply.status_code != httpx.codes.OK:
                    raise ProviderError(f"Upstox file request failed: HTTP {reply.status_code}.")
                for piece in reply.iter_bytes():
                    content += piece
                    if len(content) > _MAX_BYTES:
                        raise ProviderError("The Upstox file is too large.")
                return bytes(content), reply.headers.get("Last-Modified")
        except httpx.HTTPError as exc:
            raise ProviderError(f"Upstox file request failed: {type(exc).__name__}.") from None


def _published_at(header: str | None, fetched_at: datetime) -> datetime:
    """The file carries no date of its own, so the server's date decides which day it describes."""
    try:
        stamp = parsedate_to_datetime(header or "")
    except ValueError:
        raise ProviderError("The Upstox file has no valid publication date.") from None
    if stamp.tzinfo is None or stamp > fetched_at:
        raise ProviderError("The Upstox file's publication date is not usable.")
    return stamp.astimezone(UTC)


def _unpack(content: bytes) -> bytes:
    if not content.startswith(b"\x1f\x8b"):
        return content  # The HTTP client already unpacked it.
    unpacker = zlib.decompressobj(wbits=31)
    try:
        body = unpacker.decompress(content, _MAX_BYTES)
    except zlib.error:
        raise ProviderError("The Upstox file is damaged.") from None
    if not unpacker.eof or unpacker.unused_data:
        raise ProviderError("The Upstox file is incomplete or too large.")
    return body


def _read_rows(body: bytes) -> tuple[list[InstrumentSnapshotRow], Counter[str]]:
    kept = 0

    def keep_equity(item: dict[str, Any]) -> object:
        """Replace other segments with a marker while reading, which keeps memory use low.

        A row without a proper segment becomes an empty one, so it is counted as invalid.
        """
        nonlocal kept
        segment = item.get("segment")
        if isinstance(segment, str) and segment not in ("", "NSE_EQ"):
            return _OTHER_SEGMENT
        kept += 1
        if kept > _MAX_ROWS:
            raise ProviderError("The Upstox file has too many securities.")
        return item if segment == "NSE_EQ" else {}

    try:
        items = json.loads(body, object_hook=keep_equity)
    except ValueError:
        raise ProviderError("The Upstox file is not valid JSON.") from None
    if not isinstance(items, list):
        raise ProviderError("The Upstox file is not a list.")
    rows: list[InstrumentSnapshotRow] = []
    skipped: Counter[str] = Counter()
    for item in items:
        if item is _OTHER_SEGMENT:
            continue
        if item is None:
            skipped["INVALID"] += 1
            continue
        if not isinstance(item, dict):
            raise ProviderError("The Upstox file has an entry that is not an object.")
        series, isin = item.get("instrument_type"), item.get("isin")
        if not isinstance(series, str) or not isinstance(isin, str):
            skipped["INVALID"] += 1
            continue
        security_type = classify(series, isin)
        if security_type is None:
            skipped[series[:16]] += 1
            continue
        try:
            row = InstrumentSnapshotRow(
                symbol=item.get("trading_symbol"),  # type: ignore[arg-type]
                series=series,
                name=item.get("name"),  # type: ignore[arg-type]
                security_type=security_type,
                isin=isin,
            )
        except ValidationError:
            skipped["INVALID"] += 1
            continue
        rows.append(row)
    return rows, skipped


def classify(series: str, isin: str) -> SecurityType | None:
    """Return the kind only when the series and the ISIN agree.

    An Indian ISIN is a prefix (INE company, INF mutual fund), a 4-character issuer, a
    2-character security type, a serial and a check digit.
    """
    prefix, kind = isin[:3], isin[7:9]
    if prefix == "INE" and kind == "01" and series in _SHARE_SERIES:
        return SecurityType.EQUITY
    if prefix == "INF" and series in _ETF_SERIES:
        return SecurityType.ETF
    if prefix == "INE" and _TRUST_SERIES.get(series) == kind:
        return SecurityType.REIT_INVIT
    return None
