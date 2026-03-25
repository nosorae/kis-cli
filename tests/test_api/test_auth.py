"""Token manager tests."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

import httpx

from kis_cli.api.auth import TokenManager
from kis_cli.core.market_time import KST

if TYPE_CHECKING:
    import pytest


class _FakeClient:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = responses

    def __enter__(self) -> _FakeClient:
        return self

    def __exit__(self, *_exc_info: object) -> None:
        return None

    def post(self, _path: str, **_kwargs: object) -> httpx.Response:
        payload = self._responses.pop(0)
        request = httpx.Request("POST", "https://openapi.koreainvestment.com:9443/oauth2/tokenP")
        return httpx.Response(200, json=payload, request=request)


def test_issue_new_token(config, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "access_token": "token-123",
        "token_type": "Bearer",
        "expires_in": 3600,
        "access_token_token_expired": "2026-03-25 14:00:00",
    }
    monkeypatch.setattr(httpx, "Client", lambda *args, **kwargs: _FakeClient([payload]))

    manager = TokenManager(config)
    token = manager.get_token()

    assert token == "token-123"
    saved = json.loads(manager.token_cache_path.read_text(encoding="utf-8"))
    assert saved["access_token"] == "token-123"


def test_use_cached_token(config) -> None:
    manager = TokenManager(config)
    future = datetime.now(KST) + timedelta(hours=2)
    manager.token_cache_path.parent.mkdir(parents=True, exist_ok=True)
    manager.token_cache_path.write_text(
        json.dumps(
            {
                "access_token": "cached-token",
                "token_type": "Bearer",
                "issued_at": datetime.now(KST).isoformat(),
                "expires_at": future.isoformat(),
            },
        ),
        encoding="utf-8",
    )

    assert manager.get_token() == "cached-token"


def test_refresh_margin(config) -> None:
    manager = TokenManager(config)
    soon = datetime.now(KST) + timedelta(minutes=5)
    manager.token_cache_path.parent.mkdir(parents=True, exist_ok=True)
    manager.token_cache_path.write_text(
        json.dumps({"access_token": "soon-expired", "expires_at": soon.isoformat()}),
        encoding="utf-8",
    )

    assert manager._should_refresh({"expires_at": soon.isoformat()}) is True
