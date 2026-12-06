"""AI Research FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.ai_research.service import AIResearchService

router = build_domain_status_router("ai_research", AIResearchService)
