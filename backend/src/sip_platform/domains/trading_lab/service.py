"""Trading Lab service skeleton (implementation scoped to I1–I4)."""

from sip_platform.domains._base import BaseDomainService


class TradingLabService(BaseDomainService):
    """Skeleton service boundary for strategy schemas and bias-safe backtesting."""

    domain_key = "trading_lab"

    def supports_point_in_time(self) -> bool:
        return True
