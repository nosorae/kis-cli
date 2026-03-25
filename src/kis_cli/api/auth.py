"""Token and approval-key management for the KIS API."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast

import httpx

from kis_cli.core.market_time import KST

if TYPE_CHECKING:
    from pathlib import Path

    from kis_cli.config import KisConfig


@dataclass(frozen=True)
class CredentialStatus:
    """Cached credential metadata."""

    issued_at: datetime | None
    expires_at: datetime
    remaining_seconds: int
    cached: bool


class TokenManager:
    """Manage the KIS REST access token and WebSocket approval key."""

    TOKEN_CACHE_NAME = ".token_cache.json"
    APPROVAL_CACHE_NAME = ".approval_key.json"
    TOKEN_URL = "/oauth2/tokenP"
    APPROVAL_URL = "/oauth2/Approval"
    REFRESH_MARGIN = timedelta(minutes=10)

    def __init__(self, config: KisConfig) -> None:
        self._config = config

    @property
    def token_cache_path(self) -> Path:
        return self._config.data_dir / self.TOKEN_CACHE_NAME

    @property
    def approval_cache_path(self) -> Path:
        return self._config.data_dir / self.APPROVAL_CACHE_NAME

    def get_token(self, *, refresh: bool = False) -> str:
        cached = None if refresh else self._load_cache(self.token_cache_path)
        if cached is not None and not self._should_refresh(cached):
            return str(cached["access_token"])

        issued_at = datetime.now(KST)
        with httpx.Client(
            base_url=self._config.base_url, timeout=self._config.timeout_seconds
        ) as client:
            response = client.post(
                self.TOKEN_URL,
                json={
                    "grant_type": "client_credentials",
                    "appkey": self._config.app_key,
                    "appsecret": self._config.app_secret,
                },
                headers={"content-type": "application/json; charset=utf-8"},
            )
            response.raise_for_status()
            payload = response.json()

        expires_at = self._parse_expiry(
            payload.get("access_token_token_expired"), payload.get("expires_in")
        )
        to_cache = {
            "access_token": payload["access_token"],
            "token_type": payload.get("token_type", "Bearer"),
            "issued_at": issued_at.isoformat(),
            "expires_at": expires_at.isoformat(),
        }
        self._save_cache(self.token_cache_path, to_cache)
        return str(to_cache["access_token"])

    def get_approval_key(self, *, refresh: bool = False) -> str:
        cached = None if refresh else self._load_cache(self.approval_cache_path)
        if cached is not None and not self._should_refresh(cached):
            return str(cached["approval_key"])

        issued_at = datetime.now(KST)
        with httpx.Client(
            base_url=self._config.base_url, timeout=self._config.timeout_seconds
        ) as client:
            response = client.post(
                self.APPROVAL_URL,
                json={
                    "grant_type": "client_credentials",
                    "appkey": self._config.app_key,
                    "secretkey": self._config.app_secret,
                },
                headers={"content-type": "application/json; charset=utf-8"},
            )
            response.raise_for_status()
            payload = response.json()

        expires_at = issued_at + timedelta(hours=24)
        to_cache = {
            "approval_key": payload["approval_key"],
            "issued_at": issued_at.isoformat(),
            "expires_at": expires_at.isoformat(),
        }
        self._save_cache(self.approval_cache_path, to_cache)
        return str(to_cache["approval_key"])

    def get_token_status(self) -> CredentialStatus | None:
        cached = self._load_cache(self.token_cache_path)
        if cached is None:
            return None
        expires_at = datetime.fromisoformat(str(cached["expires_at"]))
        issued_raw = cached.get("issued_at")
        issued_at = datetime.fromisoformat(str(issued_raw)) if issued_raw else None
        remaining = max(0, int((expires_at - datetime.now(KST)).total_seconds()))
        return CredentialStatus(
            issued_at=issued_at,
            expires_at=expires_at,
            remaining_seconds=remaining,
            cached=remaining > 0,
        )

    def clear_token(self) -> None:
        self.token_cache_path.unlink(missing_ok=True)

    def _parse_expiry(self, explicit_expiry: object, expires_in: object) -> datetime:
        if isinstance(explicit_expiry, str) and explicit_expiry.strip():
            return datetime.strptime(explicit_expiry.strip(), "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=KST
            )
        expires_seconds = int(str(expires_in)) if expires_in is not None else 86400
        return datetime.now(KST) + timedelta(seconds=expires_seconds)

    def _load_cache(self, path: Path) -> dict[str, object] | None:
        try:
            return cast("dict[str, object]", json.loads(path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError):
            return None

    def _save_cache(self, path: Path, payload: dict[str, object]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _should_refresh(self, cached: dict[str, object]) -> bool:
        try:
            expires_at = datetime.fromisoformat(str(cached["expires_at"]))
        except (KeyError, TypeError, ValueError):
            return True
        return datetime.now(KST) >= expires_at - self.REFRESH_MARGIN
