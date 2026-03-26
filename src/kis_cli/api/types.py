"""Typed DTOs shared across the CLI, API, and output layers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime


class Market(StrEnum):
    """Supported markets."""

    KR = "kr"
    US = "us"


class OrderSide(StrEnum):
    """Buy or sell."""

    BUY = "buy"
    SELL = "sell"


class OrderType(StrEnum):
    """High-level order type classification."""

    MARKET = "market"
    LIMIT = "limit"
    CANCEL = "cancel"


class OrderStatus(StrEnum):
    """Normalized order status."""

    PENDING = "pending"
    FILLED = "filled"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    UNKNOWN = "unknown"


class StreamChannel(StrEnum):
    """Realtime stream channels exposed by the CLI."""

    KR_TRADE = "kr_trade"
    KR_ORDERBOOK = "kr_orderbook"
    KR_FILLS = "kr_fills"
    US_TRADE = "us_trade"
    US_FILLS = "us_fills"
    SYSTEM = "system"


@dataclass(frozen=True)
class Price:
    """Current price snapshot."""

    symbol: str
    name: str
    market: Market
    current: float
    change: float
    change_pct: float
    volume: int
    open: float
    high: float
    low: float
    currency: str | None = None
    exchange: str | None = None


@dataclass(frozen=True)
class Bar:
    """OHLCV bar."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


@dataclass(frozen=True)
class OrderLevel:
    """Single orderbook level."""

    price: float
    volume: int


@dataclass(frozen=True)
class OrderBook:
    """Top-of-book ladder."""

    symbol: str
    market: Market
    asks: list[OrderLevel]
    bids: list[OrderLevel]
    total_ask_volume: int
    total_bid_volume: int


@dataclass(frozen=True)
class Position:
    """Account holding."""

    symbol: str
    name: str
    market: Market
    qty: int
    avg_price: float
    current_price: float
    pnl: float
    pnl_pct: float
    market_value: float
    currency: str | None = None
    exchange: str | None = None


@dataclass(frozen=True)
class Balance:
    """Account balance snapshot."""

    market: Market
    positions: list[Position]
    available_cash: float
    total_value: float
    net_asset: float | None = None
    currency: str | None = None


@dataclass(frozen=True)
class Order:
    """Order snapshot."""

    order_id: str
    symbol: str
    market: Market
    side: OrderSide
    order_type: OrderType
    qty: int
    price: float | None
    status: OrderStatus
    filled_qty: int
    filled_price: float | None
    name: str | None = None
    exchange: str | None = None
    order_time: str | None = None
    raw_status: str | None = None


@dataclass(frozen=True)
class RankingItem:
    """Single entry in a market ranking list."""

    rank: int
    symbol: str
    name: str
    market: Market
    current: float
    change: float
    change_pct: float
    volume: int
    trade_amount: float | None = None
    currency: str | None = None
    exchange: str | None = None


@dataclass(frozen=True)
class StreamEvent:
    """Normalized stream event."""

    channel: StreamChannel
    market: Market
    key: str
    received_at: datetime
    fields: dict[str, str]
    parsed: dict[str, object]
    encrypted: bool = False
