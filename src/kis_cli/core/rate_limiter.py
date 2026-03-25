"""Sliding-window rate limiter for KIS HTTP requests."""

from __future__ import annotations

import threading
import time
from collections import deque


class RateLimiter:
    """Simple in-memory sliding-window limiter."""

    def __init__(self, max_calls: int = 15, period: float = 1.0) -> None:
        self._max_calls = max_calls
        self._period = period
        self._calls: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            sleep_for = 0.0
            with self._lock:
                now = time.monotonic()
                while self._calls and self._calls[0] <= now - self._period:
                    self._calls.popleft()

                if len(self._calls) < self._max_calls:
                    self._calls.append(now)
                    return

                sleep_for = self._calls[0] + self._period - now

            if sleep_for > 0:
                time.sleep(sleep_for)
