"""Market Data & Corporate Actions public contracts (Phase 2 C2–C5, ADR-004)."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp


class PermittedUse(StrEnum):
    """Vendor licensing constraints tracked in source_registry (ADR-004)."""

    PERSONAL_ONLY = "PERSONAL_ONLY"
    COMMERCIAL = "COMMERCIAL"
    SYNTHETIC_DEV = "SYNTHETIC_DEV"
    UNCONFIRMED = "UNCONFIRMED"


class DataSourceLicenceContract(BaseModel):
    """Source registry metadata governing permitted fields, caching TTL, and attribution."""

    model_config = ConfigDict(frozen=True)

    source_id: str = Field(min_length=1)
    permitted_use: PermittedUse
    freshness_tier: FreshnessTier
    attribution_text: str = Field(min_length=1)
    retention_ttl_days: int | None = Field(default=None, ge=1)


class ApprovalStatus(StrEnum):
    """Owner decision on a source. Only APPROVED sources may be fetched."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REVOKED = "REVOKED"


class RateLimit(BaseModel):
    """At most `max_requests` in any `per_seconds` window."""

    model_config = ConfigDict(frozen=True)

    max_requests: int = Field(ge=1)
    per_seconds: int = Field(ge=1)


class DataSourceContract(DataSourceLicenceContract):
    """One registered feed. A provider with several feeds has one entry for each."""

    provider_id: str
    name: str
    licence_type: str
    terms_url: str | None
    terms_note: str
    coverage: str
    fields_allowed: tuple[str, ...]
    rate_limits: tuple[RateLimit, ...]
    ai_use_allowed: bool
    approval_status: ApprovalStatus
    terms_checked_on: date | None
    approved_at: datetime | None


class SourceApprovalRequest(BaseModel):
    """An admin's statement that they read the source's current terms."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    terms_checked_on: date
    confirms_terms_allow_use: Literal[True]


class BarRequest(BaseModel):
    """Completed trading days to fetch for one instrument, both dates included."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    instrument_id: UUID
    isin: str = Field(pattern="^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
    timeframe: Literal["15m", "1d"]
    from_date: date
    to_date: date

    @model_validator(mode="after")
    def _check_order(self) -> Self:
        if self.from_date > self.to_date:
            raise ValueError("from_date cannot be after to_date.")
        return self


class MarketBarContract(BaseModel):
    """Normalized OHLCV bar contract carrying Decimal prices and mandatory provenance."""

    model_config = ConfigDict(frozen=True)

    instrument_id: UUID
    bar_timestamp: datetime
    timeframe: str = Field(pattern="^(15m|1d)$")
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int = Field(ge=0)
    provenance: ProvenanceStamp


class MarketDataPort(Protocol):
    """Boundary port exposed by market_data to downstream technicals/screener/trading_lab."""

    def get_bars(
        self,
        instrument_id: UUID,
        timeframe: str,
        freshness_tier: FreshnessTier,
    ) -> tuple[MarketBarContract, ...]:
        """Return bars strictly from a single freshness tier."""
        ...
