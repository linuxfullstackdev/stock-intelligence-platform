"""The one way to open a provider connection: approved source, configured token, shared limits."""

import threading

import httpx
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.config import Settings
from sip_platform.domains.market_data.adapters.rate_limit import RateLimiter
from sip_platform.domains.market_data.adapters.upstox import UpstoxHistoricalAdapter
from sip_platform.domains.market_data.contracts import DataSourceContract
from sip_platform.domains.market_data.errors import ProviderError
from sip_platform.domains.market_data.registry import SourceRegistryService

_registry = SourceRegistryService()
_limiters: dict[str, RateLimiter] = {}
_limiters_lock = threading.Lock()


def open_upstox(
    session_factory: sessionmaker[Session],
    source_id: str,
    settings: Settings,
    client: httpx.Client,
) -> UpstoxHistoricalAdapter:
    """Build an adapter that re-reads the source's approval before every request."""

    def load_source() -> DataSourceContract:
        with session_factory() as session:
            return _registry.require_approved(session, source_id)

    source = load_source()
    if settings.upstox_analytics_token is None:
        raise ProviderError("SIP_UPSTOX_ANALYTICS_TOKEN is not set.")
    return UpstoxHistoricalAdapter(
        load_source, settings.upstox_analytics_token, client, _shared_limiter(source)
    )


def _shared_limiter(source: DataSourceContract) -> RateLimiter:
    """Limits apply to the provider account, so all its feeds share one limiter."""
    if not source.rate_limits:
        raise ProviderError(f"Source {source.source_id} has no recorded rate limits.")
    with _limiters_lock:
        limiter = _limiters.setdefault(source.provider_id, RateLimiter(source.rate_limits))
    if limiter.limits != source.rate_limits:
        raise ProviderError(f"Rate limits for {source.provider_id} differ or changed; restart.")
    return limiter
