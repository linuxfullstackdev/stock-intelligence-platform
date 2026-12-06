"""Technical Analysis FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.technicals.service import TechnicalsService

router = build_domain_status_router("technicals", TechnicalsService)
