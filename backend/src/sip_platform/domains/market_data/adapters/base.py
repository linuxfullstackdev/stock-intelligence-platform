"""ProviderAdapter protocol and explicitly labeled SYNTHETIC dev/CI fixture stub."""

from typing import Protocol

from sip_platform.domains.market_data.contracts import (
    BarRequest,
    DataSourceLicenceContract,
    MarketBarContract,
    PermittedUse,
)
from sip_platform.shared_finance.provenance import FreshnessTier


class ProviderAdapter(Protocol):
    """Edge adapter contract preventing vendor schemas from leaking into domain services."""

    def source_metadata(self) -> DataSourceLicenceContract:
        """Return source_registry licence metadata for this provider."""
        ...

    def fetch_bars(self, request: BarRequest) -> tuple[MarketBarContract, ...]:
        """Fetch normalized bars, oldest first, tagged with source and freshness metadata."""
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

    def fetch_bars(self, request: BarRequest) -> tuple[MarketBarContract, ...]:
        raise NotImplementedError("Fixture ingestion runs in C2/C3.")
