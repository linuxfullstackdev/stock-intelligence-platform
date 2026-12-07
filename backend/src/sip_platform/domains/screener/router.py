"""Stock Screener FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.screener.service import ScreenerService

router = build_domain_status_router("screener", ScreenerService)
