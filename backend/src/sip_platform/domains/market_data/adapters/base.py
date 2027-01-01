"""ProviderAdapter protocol and explicitly labeled SYNTHETIC dev/CI fixture stub."""

from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from typing import Any, NamedTuple, Protocol

from sip_platform.domains.market_data.contracts import (
    BarRequest,
    CorporateActionKind,
    DataSourceLicenceContract,
    MarketBarContract,
    PermittedUse,
)
from sip_platform.shared_finance.provenance import FreshnessTier


class RawResponse(NamedTuple):
    """One provider response exactly as received, with the request that produced it."""

    request_path: str
    from_date: date
    to_date: date
    body: str
    fetched_at: datetime


class Quote(NamedTuple):
    """The day figures are None when the security has not traded on the day of the request."""

    last_price: Decimal
    last_trade_at: datetime
    trade_date: date
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    volume: int | None
    fetched_at: datetime


class QuoteBatch(NamedTuple):
    quotes: dict[str, Quote]  # By ISIN.
    not_priced: int  # Left out by Upstox, or never traded.
    rejected: int  # Sent with unusable figures.


class ActionRecord(NamedTuple):
    """One record as sent. `factor` is None unless it is a usable split or bonus."""

    kind: CorporateActionKind
    ex_date: date
    ratio: str | None
    factor: Fraction | None
    amount: Decimal | None
    record: dict[str, Any]
    record_sha256: str


class ProviderAdapter(Protocol):
    """Edge adapter contract preventing vendor schemas from leaking into domain services."""

    def source_metadata(self) -> DataSourceLicenceContract:
        """Return source_registry licence metadata for this provider."""
        ...

    def download(self, request: BarRequest) -> Iterator[RawResponse]:
        """Yield raw responses, oldest period first, without interpreting them."""
        ...

    def parse(self, raw: RawResponse, request: BarRequest) -> tuple[MarketBarContract, ...]:
        """Validate one response and return its bars, oldest first, with provenance."""
        ...


class SyntheticFixtureAdapter:
    """Deterministic stub adapter explicitly labeled SYNTHETIC for B1/CI testing only."""

    def source_metadata(self) -> DataSourceLicenceContract:
        return DataSourceLicenceContract(
            source_id="synthetic_dev_fixture",
            permitted_use=PermittedUse.SYNTHETIC_DEV,
            freshness_tier=FreshnessTier.SYNTHETIC,
            attribution_text="Synthetic test fixture — not real NSE market data",
            retention_ttl_days=None,
        )

    def download(self, request: BarRequest) -> Iterator[RawResponse]:
        raise NotImplementedError("Synthetic bars come from test fixtures.")

    def parse(self, raw: RawResponse, request: BarRequest) -> tuple[MarketBarContract, ...]:
        raise NotImplementedError("Synthetic bars come from test fixtures.")
