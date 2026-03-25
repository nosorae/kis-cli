"""Thin, typed HTTP client for KIS REST APIs."""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import httpx

from kis_cli import __version__
from kis_cli.api.auth import TokenManager
from kis_cli.api.errors import (
    KisApiError,
    KisRateLimitError,
    KisTokenExpiredError,
    KisTransportError,
)
from kis_cli.core.rate_limiter import RateLimiter

if TYPE_CHECKING:
    from kis_cli.config import KisConfig


class KisClient:
    """Synchronous KIS REST client with retries and secret-safe request handling."""

    MAX_RETRIES = 3

    def __init__(
        self,
        config: KisConfig,
        *,
        auth: TokenManager | None = None,
        rate_limiter: RateLimiter | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config
        self._auth = auth or TokenManager(config)
        self._rate_limiter = rate_limiter or RateLimiter()
        self._http = httpx.Client(
            base_url=self.config.base_url,
            timeout=httpx.Timeout(self.config.timeout_seconds, connect=5.0),
            headers={"user-agent": f"kis-cli/{__version__}"},
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> KisClient:
        return self

    def __exit__(self, *_exc_info: object) -> None:
        self.close()

    def get(
        self,
        path: str,
        *,
        tr_id: str,
        params: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        return self._request("GET", path, tr_id=tr_id, params=params)

    def post(
        self,
        path: str,
        *,
        tr_id: str,
        body: Mapping[str, str],
        include_hashkey: bool = True,
    ) -> dict[str, Any]:
        hashkey = self.get_hashkey(body) if include_hashkey else None
        return self._request("POST", path, tr_id=tr_id, json_body=body, hashkey=hashkey)

    def get_hashkey(self, body: Mapping[str, str]) -> str:
        response = self._http.post(
            "/uapi/hashkey",
            headers={
                "content-type": "application/json; charset=utf-8",
                "appkey": self.config.app_key,
                "appsecret": self.config.app_secret,
            },
            json=body,
        )
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:  # pragma: no cover - thin wrapper
            raise KisTransportError(f"hashkey request failed: {exc}") from exc

        payload = response.json()
        hashkey = payload.get("HASH")
        if not isinstance(hashkey, str) or not hashkey:
            raise KisTransportError("hashkey response did not include HASH")
        return hashkey

    def _request(
        self,
        method: str,
        path: str,
        *,
        tr_id: str,
        params: Mapping[str, str] | None = None,
        json_body: Mapping[str, str] | None = None,
        hashkey: str | None = None,
    ) -> dict[str, Any]:
        last_error: Exception | None = None

        for attempt in range(self.MAX_RETRIES):
            self._rate_limiter.acquire()
            headers = self._build_headers(tr_id=tr_id, hashkey=hashkey)
            try:
                response = self._http.request(
                    method,
                    path,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
                response.raise_for_status()
                return self._parse_response(response.json())
            except KisTokenExpiredError as exc:
                last_error = exc
                self._auth.get_token(refresh=True)
                continue
            except KisRateLimitError as exc:
                last_error = exc
                if attempt == self.MAX_RETRIES - 1:
                    break
                time.sleep(2**attempt)
            except (httpx.NetworkError, httpx.TimeoutException) as exc:
                last_error = exc
                if attempt == self.MAX_RETRIES - 1:
                    break
                time.sleep(2**attempt)
            except httpx.HTTPStatusError as exc:
                last_error = exc
                detail = exc.response.text[:500]
                raise KisTransportError(f"http error {exc.response.status_code}: {detail}") from exc

        raise KisTransportError(
            f"request failed after {self.MAX_RETRIES} attempts: {last_error or 'unknown error'}",
        )

    def _build_headers(self, *, tr_id: str, hashkey: str | None = None) -> dict[str, str]:
        headers = {
            "content-type": "application/json; charset=utf-8",
            "authorization": f"Bearer {self._auth.get_token()}",
            "appkey": self.config.app_key,
            "appsecret": self.config.app_secret,
            "tr_id": tr_id,
            "custtype": "P",
        }
        if hashkey is not None:
            headers["hashkey"] = hashkey
        return headers

    def _parse_response(self, payload: dict[str, Any]) -> dict[str, Any]:
        rt_cd = payload.get("rt_cd")
        if rt_cd in (None, "0", 0):
            return payload

        msg_cd = str(payload.get("msg_cd", "UNKNOWN"))
        msg1 = str(payload.get("msg1", "KIS API error"))
        if msg_cd == "EGW00123":
            raise KisTokenExpiredError(msg_cd=msg_cd, msg1=msg1, payload=payload)
        if msg_cd == "EGW00201":
            raise KisRateLimitError(msg_cd=msg_cd, msg1=msg1, payload=payload)
        raise KisApiError(msg_cd=msg_cd, msg1=msg1, payload=payload)

    @staticmethod
    def redact_mapping(mapping: Mapping[str, Any]) -> dict[str, Any]:
        """Return a copy of a mapping with obvious secrets redacted."""

        redacted: dict[str, Any] = {}
        for key, value in mapping.items():
            lowered = key.lower()
            if lowered in {"authorization", "appsecret", "appkey", "approval_key", "secretkey"}:
                redacted[key] = "***"
            elif isinstance(value, Mapping):
                redacted[key] = KisClient.redact_mapping(value)
            else:
                redacted[key] = value
        return redacted

    @staticmethod
    def dump_json(data: Mapping[str, Any]) -> str:
        return json.dumps(KisClient.redact_mapping(data), ensure_ascii=False, default=str)
