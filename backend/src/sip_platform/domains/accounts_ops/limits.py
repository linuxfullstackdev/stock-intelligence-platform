"""Sign-in limits approved by the owner on 2026-12-28 (SIP-63 / B5)."""

import hashlib
from ipaddress import IPv6Address, IPv6Network, ip_address
from typing import Annotated

from fastapi import Depends, Request

from sip_platform.core.rate_limit import RateLimit, RateLimiter

_MINUTE = 60

WRONG_PASSWORDS = RateLimit("account", 5, 15 * _MINUTE, block_seconds=15 * _MINUTE)
SIGN_INS = RateLimit("sign-in", 20, 15 * _MINUTE)
REGISTRATIONS = RateLimit("register", 5, 60 * _MINUTE)
RENEWALS = RateLimit("refresh", 30, 15 * _MINUTE)


def account_key(email: str) -> str:
    """Hide the address in Redis. Unknown addresses count too, so limits reveal no accounts."""
    return hashlib.sha256(email.encode()).hexdigest()


def get_rate_limiter(request: Request) -> RateLimiter:
    limiter: RateLimiter = request.app.state.rate_limiter
    return limiter


def get_client_address(request: Request) -> str:
    """The peer's address. One IPv6 customer usually holds a whole /64, so count that as one."""
    host = request.client.host if request.client else "unknown"
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return str(IPv6Network((int(address), 64), strict=False))
    return str(address)


RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
ClientAddressDep = Annotated[str, Depends(get_client_address)]
