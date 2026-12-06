"""Academy (LMS) service skeleton (implementation scoped to K1–K4)."""

from sip_platform.domains._base import BaseDomainService


class AcademyService(BaseDomainService):
    """Skeleton service boundary for LMS content, quizzes, and ES/PG fallback search."""

    domain_key = "academy"

    def search_fallback_enabled(self) -> bool:
        return True
