"""Fundamental Research FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.fundamentals.service import FundamentalsService

router = build_domain_status_router("fundamentals", FundamentalsService)
