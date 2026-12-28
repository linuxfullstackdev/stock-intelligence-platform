"""Sliding-window rate limits kept in Redis, or in this process while Redis is down (B5)."""

import logging
import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from sip_platform.core.exceptions import RateLimitedError

_log = logging.getLogger(__name__)

REDIS_TIMEOUT_SECONDS = 0.5
REDIS_PAUSE_SECONDS = 30.0  # After a failure, so that an outage does not slow every request.
MAX_LOCAL_KEYS = 10_000

# One atomic step, so parallel requests cannot all pass before the first one is counted.
# It returns 0 when the request is allowed, otherwise the milliseconds left to wait.
_SCRIPT = """
local blocked = redis.call('PTTL', KEYS[2])
if blocked > 0 then return blocked end
local limit, window, block = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local used = redis.call('ZCARD', KEYS[1])
if used >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return math.max(1, tonumber(oldest[2]) + window - now)
end
if block > 0 and used + 1 >= limit then
  redis.call('SET', KEYS[2], 1, 'PX', block)
  redis.call('DEL', KEYS[1])
else
  redis.call('ZADD', KEYS[1], now, ARGV[4])
  redis.call('PEXPIRE', KEYS[1], window)
end
return 0
"""


@dataclass(frozen=True)
class RateLimit:
    """Allow `limit` requests per window. With a block, the last one starts a fixed wait."""

    name: str
    limit: int
    window_seconds: int
    block_seconds: int = 0


class RateLimiter:
    """Count requests per key and raise `RateLimitedError` when there are too many."""

    def __init__(
        self, redis_url: str | None, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._redis: Any = (
            Redis.from_url(
                redis_url,
                socket_connect_timeout=REDIS_TIMEOUT_SECONDS,
                socket_timeout=REDIS_TIMEOUT_SECONDS,
                retry=Retry(NoBackoff(), 0),
            )
            if redis_url
            else None
        )
        self._clock = clock
        self._redis_paused_until = -math.inf
        self._lock = threading.Lock()
        self._used: dict[str, list[float]] = {}
        self._expires: dict[str, float] = {}
        self._blocked: dict[str, float] = {}

    def hit(self, rule: RateLimit, key: str) -> None:
        """Count one request, or refuse it. A refused request is not counted."""
        name = f"sip:limit:{rule.name}:{key}"
        wait = self._on_redis(
            lambda redis: (
                int(
                    redis.eval(
                        _SCRIPT,
                        2,
                        name,
                        f"{name}:blocked",
                        rule.limit,
                        rule.window_seconds * 1000,
                        rule.block_seconds * 1000,
                        uuid4().hex,
                    )
                )
                / 1000
            )
        )
        if wait is None:
            wait = self._hit_local(rule, name)
        if wait > 0:
            raise RateLimitedError(math.ceil(wait))

    def clear(self, rule: RateLimit, key: str) -> None:
        """Forget the key, for example after a correct password."""
        name = f"sip:limit:{rule.name}:{key}"
        self._on_redis(lambda redis: float(redis.delete(name, f"{name}:blocked")))
        with self._lock:
            self._forget(name)

    def _on_redis(self, call: Callable[[Any], float]) -> float | None:
        if self._redis is None or self._clock() < self._redis_paused_until:
            return None
        try:
            return call(self._redis)
        except (RedisError, OSError) as exc:
            self._redis_paused_until = self._clock() + REDIS_PAUSE_SECONDS
            _log.warning("Rate limits are using local memory: %s", type(exc).__name__)
            return None

    def _hit_local(self, rule: RateLimit, name: str) -> float:
        with self._lock:
            now = self._clock()
            blocked = self._blocked.get(name, now)
            if blocked > now:
                return blocked - now
            used = [t for t in self._used.get(name, []) if t > now - rule.window_seconds]
            if len(used) >= rule.limit:
                return used[0] + rule.window_seconds - now
            if name not in self._expires and (wait := self._wait_for_room(now)) > 0:
                return wait
            self._forget(name)
            if rule.block_seconds and len(used) + 1 >= rule.limit:
                self._blocked[name] = self._expires[name] = now + rule.block_seconds
            else:
                self._used[name] = [*used, now]
                self._expires[name] = now + rule.window_seconds
            return 0

    def _wait_for_room(self, now: float) -> float:
        """Never drop an active limit to make room: that would let an attacker reset it."""
        if len(self._expires) >= MAX_LOCAL_KEYS:
            for name in [name for name, end in self._expires.items() if end <= now]:
                self._forget(name)
        if len(self._expires) < MAX_LOCAL_KEYS:
            return 0
        return min(self._expires.values()) - now

    def _forget(self, name: str) -> None:
        for store in (self._used, self._expires, self._blocked):
            store.pop(name, None)
