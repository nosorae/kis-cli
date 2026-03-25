"""Typed KIS API exceptions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class KisApiError(Exception):
    """Base exception for KIS API failures."""

    msg_cd: str
    msg1: str
    payload: dict[str, Any] | None = None

    def __str__(self) -> str:
        return f"[{self.msg_cd}] {self.msg1}"


class KisRateLimitError(KisApiError):
    """Raised when the KIS API rejects a request due to rate limiting."""


class KisTokenExpiredError(KisApiError):
    """Raised when the KIS token is expired or rejected."""


class KisTransportError(RuntimeError):
    """Raised when an HTTP transport request fails outside of KIS rt_cd handling."""
