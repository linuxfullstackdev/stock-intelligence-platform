"""Market Data & Corporate Actions public contracts (Phase 2 C2–C5, ADR-004)."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from sip_platform.shared_finance.provenance import FreshnessTier, ProvenanceStamp


class PermittedUse(StrEnum):
    """Vendor licensing constraints tracked in source_registry (ADR-004)."""

    PERSONAL_ONLY = "PERSONAL_ONLY"
    COMMERCIAL = "COMMERCIAL"
    SYNTHETIC_DEV = "SYNTHETIC_DEV"


class DataSourceLicenceContract(BaseModel):
    """Source registry metadata governing permitted fields, caching TTL, and attribution."""

    model_config = ConfigDict(frozen=True)

    source_id: str = Field(min_length=1)
    permitted_use: PermittedUse
    freshness_tier: FreshnessTier
    attribution_text: str = Field(min_length=1)
    retention_ttl_days: int | None = Field(default=None, ge=1)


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
