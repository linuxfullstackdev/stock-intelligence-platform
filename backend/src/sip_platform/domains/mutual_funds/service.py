"""Mutual Fund Screener service skeleton (implementation scoped to G1–G3)."""

from uuid import UUID

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.mutual_funds.contracts import MutualFundIdentityContract


class MutualFundsService(BaseDomainService):
    """Skeleton service boundary for mutual-fund identity and TRI benchmark analytics."""

    domain_key = "mutual_funds"

    def get_scheme_variant(self, scheme_variant_id: UUID) -> MutualFundIdentityContract | None:
        raise NotImplementedError("Mutual-fund master and analytics are scheduled for G1/G2.")
