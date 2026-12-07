"""Trade Journal service skeleton (implementation scoped to L1–L2)."""

from sip_platform.domains._base import BaseDomainService


class JournalService(BaseDomainService):
    """Skeleton service boundary for private trade journaling and behavioural analytics."""

    domain_key = "journal"

    def is_private_by_default(self) -> bool:
        return True
