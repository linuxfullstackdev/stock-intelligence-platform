"""Market Data service skeleton (implementation scoped to C2–C5)."""

from uuid import UUID

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.market_data.contracts import MarketBarContract
from sip_platform.shared_finance.provenance import FreshnessTier


class MarketDataService(BaseDomainService):
    """Skeleton service isolating provider adapters from normalized market series."""

    domain_key = "market_data"

    def get_bars(
        self,
        instrument_id: UUID,
        timeframe: str,
        freshness_tier: FreshnessTier,
    ) -> tuple[MarketBarContract, ...]:
        raise NotImplementedError("Market-data bar queries are scheduled for C3 (SIP-23).")
