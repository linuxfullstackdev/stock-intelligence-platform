"""Stock Screener service skeleton (implementation scoped to E1–E5)."""

from uuid import UUID

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.screener.contracts import FilterPredicateContract


class ScreenerService(BaseDomainService):
    """Skeleton service boundary for typed filter DSL and saved screens."""

    domain_key = "screener"

    def execute_predicates(
        self,
        predicates: tuple[FilterPredicateContract, ...],
        *,
        limit: int = 100,
    ) -> tuple[UUID, ...]:
        raise NotImplementedError("Screener execution is scheduled for E1/E2 (SIP-29/SIP-30).")
