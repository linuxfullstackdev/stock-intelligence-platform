"""In-process rate limiter honouring every limit a provider publishes."""

import threading
import time
from collections import deque
from collections.abc import Callable, Sequence

from sip_platform.domains.market_data.contracts import RateLimit


class RateLimiter:
    """Block until a request fits inside all windows. Share one per provider account.

    It counts requests in this process only, so C3 must run one fetching process per provider.
    """

    def __init__(
        self,
        limits: Sequence[RateLimit],
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not limits:
            raise ValueError("A provider without recorded rate limits cannot be called.")
        self._limits = tuple(limits)
        self._longest = max(limit.per_seconds for limit in limits)
        self._sent: deque[float] = deque()
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()

    @property
    def limits(self) -> tuple[RateLimit, ...]:
        return self._limits

    def acquire(self) -> None:
        with self._lock:
            while (wait := self._wait_seconds()) > 0:
                self._sleep(wait)
            self._sent.append(self._clock())

    def _wait_seconds(self) -> float:
        now = self._clock()
        while self._sent and self._sent[0] <= now - self._longest:
            self._sent.popleft()
        waits = [
            self._sent[-limit.max_requests] + limit.per_seconds - now
            for limit in self._limits
            if len(self._sent) >= limit.max_requests
        ]
        return max(waits, default=0.0)
