"""Technical Analysis service skeleton (implementation scoped to F2–F4)."""

from uuid import UUID

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.technicals.contracts import IndicatorValueContract


class TechnicalsService(BaseDomainService):
    """Skeleton service boundary for technical indicator series and signal separation."""

    domain_key = "technicals"

    def compute_series(
        self,
        instrument_id: UUID,
        indicator_key: str,
        period: int,
    ) -> tuple[IndicatorValueContract, ...]:
        raise NotImplementedError("Technical indicator calculations are scheduled for F2 (SIP-35).")
