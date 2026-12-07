"""Market Data FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.market_data.service import MarketDataService

router = build_domain_status_router("market_data", MarketDataService)
