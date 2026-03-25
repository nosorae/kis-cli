"""KIS WebSocket bootstrap and streaming helpers."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

import websockets

from kis_cli.api.auth import TokenManager
from kis_cli.api.types import Market, StreamChannel, StreamEvent
from kis_cli.core.stream_router import parse_data_message, parse_system_message

if TYPE_CHECKING:
    from collections.abc import Callable

    from kis_cli.config import KisConfig

STREAM_EXCHANGE_CODES = {
    "NASD": "NAS",
    "NYSE": "NYS",
    "AMEX": "AMS",
    "SEHK": "HKS",
    "SHAA": "SHS",
    "SZAA": "SZS",
    "TKSE": "TSE",
    "HASE": "HNX",
    "VNSE": "HSX",
}


@dataclass(frozen=True)
class Subscription:
    """Realtime subscription descriptor."""

    tr_id: str
    tr_key: str
    market: Market
    channel: StreamChannel

    def message(self, approval_key: str) -> dict[str, object]:
        return {
            "header": {
                "approval_key": approval_key,
                "content-type": "utf-8",
                "custtype": "P",
                "tr_type": "1",
            },
            "body": {"input": {"tr_id": self.tr_id, "tr_key": self.tr_key}},
        }


def kr_trade_subscription(symbol: str) -> Subscription:
    return Subscription("H0STCNT0", symbol, Market.KR, StreamChannel.KR_TRADE)


def kr_orderbook_subscription(symbol: str) -> Subscription:
    return Subscription("H0STASP0", symbol, Market.KR, StreamChannel.KR_ORDERBOOK)


def kr_fills_subscription(hts_id: str, *, is_paper: bool = False) -> Subscription:
    return Subscription(
        "H0STCNI9" if is_paper else "H0STCNI0", hts_id, Market.KR, StreamChannel.KR_FILLS
    )


def us_trade_subscription(symbol: str, exchange: str) -> Subscription:
    exchange_code = STREAM_EXCHANGE_CODES[exchange]
    return Subscription(
        "HDFSCNT0", f"D{exchange_code}{symbol.upper()}", Market.US, StreamChannel.US_TRADE
    )


def us_fills_subscription(hts_id: str, *, is_paper: bool = False) -> Subscription:
    return Subscription(
        "H0GSCNI9" if is_paper else "H0GSCNI0", hts_id, Market.US, StreamChannel.US_FILLS
    )


class KisWebSocketClient:
    """Manage approval key bootstrap and streaming sessions."""

    def __init__(
        self, config: KisConfig, *, auth: TokenManager | None = None, max_retries: int = 3
    ) -> None:
        self._config = config
        self._auth = auth or TokenManager(config)
        self._max_retries = max_retries

    def status(self) -> dict[str, object]:
        return {
            "ws_url": f"{self._config.ws_url}/tryitout",
            "approval_key_ready": bool(self._auth.get_approval_key()),
            "hts_id_configured": self._config.hts_id is not None,
        }

    def smoke(self, *, timeout: float = 5.0) -> dict[str, object]:
        asyncio.run(self._smoke(timeout))
        return self.status() | {"connected": True}

    async def _smoke(self, timeout: float) -> None:
        uri = f"{self._config.ws_url}/tryitout"
        async with asyncio.timeout(timeout):
            async with websockets.connect(uri, ping_interval=None):
                return

    def run(
        self,
        subscriptions: list[Subscription],
        *,
        on_event: Callable[[StreamEvent], None],
        max_events: int = 0,
        timeout: float | None = None,
        include_system: bool = False,
    ) -> None:
        asyncio.run(
            self._run(
                subscriptions,
                on_event=on_event,
                max_events=max_events,
                timeout=timeout,
                include_system=include_system,
            ),
        )

    async def _run(
        self,
        subscriptions: list[Subscription],
        *,
        on_event: Callable[[StreamEvent], None],
        max_events: int,
        timeout: float | None,
        include_system: bool,
    ) -> None:
        approval_key = self._auth.get_approval_key()
        uri = f"{self._config.ws_url}/tryitout"
        state: dict[str, dict[str, str]] = {}
        seen_events = 0

        for attempt in range(self._max_retries):
            try:
                async with websockets.connect(uri, ping_interval=None) as websocket:
                    for subscription in subscriptions:
                        await websocket.send(json.dumps(subscription.message(approval_key)))

                    while True:
                        raw_msg = (
                            await asyncio.wait_for(websocket.recv(), timeout=timeout)
                            if timeout is not None
                            else await websocket.recv()
                        )
                        raw = raw_msg if isinstance(raw_msg, str) else raw_msg.decode()

                        if raw.startswith("0|") or raw.startswith("1|"):
                            events = parse_data_message(raw, state)
                            for event in events:
                                on_event(event)
                                seen_events += 1
                                if max_events > 0 and seen_events >= max_events:
                                    return
                            continue

                        events, is_pingpong = parse_system_message(raw, state)
                        if include_system:
                            for event in events:
                                on_event(event)
                        if is_pingpong:
                            await websocket.pong(raw)
            except TimeoutError:
                return
            except websockets.ConnectionClosed:
                if attempt == self._max_retries - 1:
                    raise
                await asyncio.sleep(2**attempt)
