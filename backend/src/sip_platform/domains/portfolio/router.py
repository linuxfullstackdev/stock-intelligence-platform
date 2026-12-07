"""Portfolio FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.portfolio.service import PortfolioService

router = build_domain_status_router("portfolio", PortfolioService)
