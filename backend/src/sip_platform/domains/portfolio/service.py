"""Portfolio service skeleton (implementation scoped to H1–H3)."""

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.portfolio.contracts import CostBasisMethod


class PortfolioService(BaseDomainService):
    """Skeleton service boundary for FIFO transaction ledgers and XIRR analytics."""

    domain_key = "portfolio"

    def get_cost_basis_method(self) -> CostBasisMethod:
        return CostBasisMethod.FIFO
