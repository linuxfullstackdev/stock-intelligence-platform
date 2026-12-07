"""Academy (LMS) FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.academy.service import AcademyService

router = build_domain_status_router("academy", AcademyService)
