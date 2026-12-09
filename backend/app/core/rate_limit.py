"""Minimal thread-safe rate limiter enforcing a minimum interval between calls."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable


class MinIntervalRateLimiter:
    """Blocks so that consecutive `acquire()` calls are at least `min_interval` seconds apart.

    `clock` and `sleep` are injectable so tests can verify behaviour without real waiting.
    """

    def __init__(
        self,
        min_interval: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if min_interval < 0:
            raise ValueError("min_interval must be >= 0")
        self.min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last: float | None = None

    def acquire(self) -> None:
        with self._lock:
            now = self._clock()
            if self._last is not None:
                wait = self._last + self.min_interval - now
                if wait > 0:
                    self._sleep(wait)
                    now = self._clock()
            self._last = now

    def penalize(self, seconds: float) -> None:
        """Push the next allowed call further out (e.g. after a 503/429 from the server)."""
        with self._lock:
            base = self._last if self._last is not None else self._clock()
            self._last = max(base, self._clock()) + max(seconds, 0) - self.min_interval
