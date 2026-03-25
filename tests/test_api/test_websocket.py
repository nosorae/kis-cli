"""WebSocket client tests."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import websockets

from kis_cli.api.auth import TokenManager
from kis_cli.api.types import StreamChannel
from kis_cli.api.websocket import KisWebSocketClient, us_trade_subscription


class _FakeAuth(TokenManager):
    def __init__(self) -> None:  # pragma: no cover - intentionally bypass parent init
        pass

    def get_approval_key(self) -> str:
        return "approval-key"


class _FakeWebSocket:
    def __init__(self, messages: list[object]) -> None:
        self.messages = list(messages)
        self.sent: list[str] = []
        self.pongs: list[str] = []

    async def __aenter__(self) -> _FakeWebSocket:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def send(self, message: str) -> None:
        self.sent.append(message)

    async def recv(self) -> str:
        next_item = self.messages.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        if next_item == "__sleep__":
            await asyncio.sleep(0.1)
            return ""
        return str(next_item)

    async def pong(self, payload: str) -> None:
        self.pongs.append(payload)


class _ConnectFactory:
    def __init__(self, sessions: list[_FakeWebSocket]) -> None:
        self.sessions = sessions
        self.calls = 0

    def __call__(self, *_args: Any, **_kwargs: Any) -> _FakeWebSocket:
        session = self.sessions[self.calls]
        self.calls += 1
        return session


def test_websocket_smoke_connects(config, monkeypatch) -> None:
    session = _FakeWebSocket([])
    monkeypatch.setattr(
        "kis_cli.api.websocket.websockets.connect", lambda *_args, **_kwargs: session
    )

    client = KisWebSocketClient(config, auth=_FakeAuth())

    result = client.smoke()

    assert result["connected"] is True


def test_websocket_run_reconnects_and_stops_after_event(config, monkeypatch) -> None:
    ack = json.dumps(
        {
            "header": {"tr_id": "HDFSCNT0", "tr_key": "DNASAAPL", "encrypt": "N"},
            "body": {"rt_cd": "0", "msg1": "SUBSCRIBE OK", "output": {}},
        }
    )
    trade_payload = "^".join(
        [
            "DNASAAPL",
            "0",
            "20260324",
            "20260324",
            "133000",
            "20260325",
            "023000",
            "250.10",
            "251.00",
            "249.90",
            "250.55",
            "2",
            "1.23",
            "0.49",
            "250.50",
            "250.60",
            "10",
            "12",
            "77",
            "10767229",
            "100000",
            "1",
            "1",
            "1",
            "1",
        ]
    )
    sessions = [
        _FakeWebSocket([ack, websockets.ConnectionClosedOK(None, None)]),
        _FakeWebSocket([f"0|HDFSCNT0|1|{trade_payload}"]),
    ]
    factory = _ConnectFactory(sessions)
    monkeypatch.setattr("kis_cli.api.websocket.websockets.connect", factory)
    original_sleep = asyncio.sleep
    monkeypatch.setattr(
        "kis_cli.api.websocket.asyncio.sleep", lambda *_args, **_kwargs: original_sleep(0)
    )

    client = KisWebSocketClient(config, auth=_FakeAuth(), max_retries=2)
    seen = []

    client.run([us_trade_subscription("AAPL", "NASD")], on_event=seen.append, max_events=1)

    assert factory.calls == 2
    assert len(seen) == 1
    assert seen[0].channel == StreamChannel.US_TRADE
    assert seen[0].parsed["symbol"] == "AAPL"
    assert sessions[0].sent
    assert sessions[1].sent


def test_websocket_run_timeout_returns(config, monkeypatch) -> None:
    session = _FakeWebSocket(["__sleep__"])
    monkeypatch.setattr(
        "kis_cli.api.websocket.websockets.connect", lambda *_args, **_kwargs: session
    )

    client = KisWebSocketClient(config, auth=_FakeAuth())

    client.run([us_trade_subscription("AAPL", "NASD")], on_event=lambda _event: None, timeout=0.01)

    assert session.sent
