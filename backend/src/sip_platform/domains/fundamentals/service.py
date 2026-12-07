"""Fundamental Research service skeleton (implementation scoped to D1–D3)."""

from uuid import UUID

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.fundamentals.contracts import FundamentalMetricContract
from sip_platform.shared_finance.provenance import StatementBasis


class FundamentalsService(BaseDomainService):
    """Skeleton service boundary for normalized statements and versioned ratio calculations."""

    domain_key = "fundamentals"

    def get_metric(
        self,
        instrument_id: UUID,
        formula_key: str,
        preferred_basis: StatementBasis = StatementBasis.CONSOLIDATED,
    ) -> FundamentalMetricContract:
        raise NotImplementedError("Fundamental metric calculations are scheduled for D2/D3.")
