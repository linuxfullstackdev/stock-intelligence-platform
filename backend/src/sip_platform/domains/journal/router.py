"""Trade Journal FastAPI router skeleton."""

from sip_platform.domains._base import build_domain_status_router
from sip_platform.domains.journal.service import JournalService

router = build_domain_status_router("journal", JournalService)
