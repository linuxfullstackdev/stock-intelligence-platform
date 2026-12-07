"""Instrument Master service skeleton (implementation scoped to C1)."""

from sip_platform.domains._base import BaseDomainService
from sip_platform.domains.instruments.contracts import InstrumentContract


class InstrumentMasterService(BaseDomainService):
    """Skeleton service boundary for stable instrument identity and reconciliation."""

    domain_key = "instruments"

    def resolve_by_symbol(self, exchange: str, symbol: str) -> InstrumentContract | None:
        raise NotImplementedError("Instrument resolution is scheduled for C1 (SIP-21).")
