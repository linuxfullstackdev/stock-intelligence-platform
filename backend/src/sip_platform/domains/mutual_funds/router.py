"""Mutual Fund Screener FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.mutual_funds.service import MutualFundsService

router = build_domain_status_router("mutual_funds", MutualFundsService)
