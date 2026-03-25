"""Rate limiter tests."""

from __future__ import annotations

import time

from kis_cli.core.rate_limiter import RateLimiter


def test_within_limit() -> None:
    limiter = RateLimiter(max_calls=5, period=1.0)
    started = time.monotonic()
    for _ in range(5):
        limiter.acquire()
    assert time.monotonic() - started < 0.5


def test_exceed_limit() -> None:
    limiter = RateLimiter(max_calls=2, period=0.2)
    started = time.monotonic()
    for _ in range(3):
        limiter.acquire()
    assert time.monotonic() - started >= 0.19
