"""HTTP client tests."""

from __future__ import annotations

from unittest.mock import MagicMock

import httpx
import pytest

from kis_cli.api.client import KisClient
from kis_cli.api.errors import KisApiError, KisTransportError


def test_get_success(config, mock_auth) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json={"rt_cd": "0", "output": {"ok": True}})
    )
    client = KisClient(config, auth=mock_auth, transport=transport)

    result = client.get("/uapi/test", tr_id="TEST_TR", params={"x": "1"})

    assert result["output"]["ok"] is True


def test_get_error_response(config, mock_auth) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, json={"rt_cd": "1", "msg_cd": "APBK0918", "msg1": "bad symbol"}
        ),
    )
    client = KisClient(config, auth=mock_auth, transport=transport)

    with pytest.raises(KisApiError) as exc_info:
        client.get("/uapi/test", tr_id="TEST_TR", params={})

    assert exc_info.value.msg_cd == "APBK0918"


def test_token_expired_auto_refresh(config) -> None:
    auth = MagicMock()
    auth.get_token.return_value = "test-token"
    calls = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(200, json={"rt_cd": "1", "msg_cd": "EGW00123", "msg1": "expired"})
        return httpx.Response(200, json={"rt_cd": "0", "output": {"ok": True}})

    client = KisClient(config, auth=auth, transport=httpx.MockTransport(handler))

    result = client.get("/uapi/test", tr_id="TEST_TR", params={})

    assert result["output"]["ok"] is True
    auth.get_token.assert_any_call(refresh=True)


def test_post_with_hashkey(config, mock_auth) -> None:
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        if request.url.path == "/uapi/hashkey":
            return httpx.Response(200, json={"HASH": "hash-value"})
        return httpx.Response(200, json={"rt_cd": "0", "output": {"ODNO": "123"}})

    client = KisClient(config, auth=mock_auth, transport=httpx.MockTransport(handler))
    result = client.post(
        "/uapi/domestic-stock/v1/trading/order-cash", tr_id="TEST_TR", body={"foo": "bar"}
    )

    assert result["output"]["ODNO"] == "123"
    assert seen_paths == ["/uapi/hashkey", "/uapi/domestic-stock/v1/trading/order-cash"]


def test_network_error_retry(config, mock_auth) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    client = KisClient(config, auth=mock_auth, transport=httpx.MockTransport(handler))

    with pytest.raises(KisTransportError):
        client.get("/uapi/test", tr_id="TEST_TR", params={})
