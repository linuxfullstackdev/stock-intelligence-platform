"""Edge provider adapter contracts encapsulated strictly inside market_data (ADR-002)."""

from sip_platform.domains.market_data.adapters.base import ProviderAdapter, SyntheticFixtureAdapter

__all__ = ["ProviderAdapter", "SyntheticFixtureAdapter"]
