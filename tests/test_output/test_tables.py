"""Tests for output rendering functions (tables.py & formatter.py)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from unittest.mock import MagicMock

from kis_cli.api.types import (
    Balance,
    Bar,
    Market,
    Order,
    OrderBook,
    OrderLevel,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    Price,
)
from kis_cli.output.formatter import _to_jsonable, emit
from kis_cli.output.tables import (
    render_balance,
    render_bars,
    render_orderbook,
    render_orders,
    render_price,
)

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

def _kr_price() -> Price:
    return Price(
        symbol="005930",
        name="Samsung",
        market=Market.KR,
        current=72000,
        change=1500,
        change_pct=2.13,
        volume=12345678,
        open=70500,
        high=72500,
        low=70000,
    )


def _us_price() -> Price:
    return Price(
        symbol="AAPL",
        name="Apple Inc.",
        market=Market.US,
        current=189.50,
        change=-1.25,
        change_pct=-0.66,
        volume=54321000,
        open=190.00,
        high=191.00,
        low=188.75,
    )


def _sample_order() -> Order:
    return Order(
        order_id="ORD001",
        symbol="005930",
        market=Market.KR,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        qty=10,
        price=72000.0,
        status=OrderStatus.FILLED,
        filled_qty=10,
        filled_price=72000.0,
    )


# ---------------------------------------------------------------------------
# formatter.py tests
# ---------------------------------------------------------------------------

class TestToJsonable:
    def test_enum(self) -> None:
        assert _to_jsonable(Market.KR) == "kr"
        assert _to_jsonable(OrderSide.BUY) == "buy"

    def test_datetime(self) -> None:
        dt = datetime(2026, 1, 15, 9, 30, 0, tzinfo=UTC)
        result = _to_jsonable(dt)
        assert result == "2026-01-15T09:30:00+00:00"


class TestEmit:
    def test_emit_json_dataclass(self, capsys):  # noqa: ANN001
        price = _kr_price()
        emit(price, fmt="json", render_text=lambda _: None)
        out = capsys.readouterr().out
        data = json.loads(out)
        assert data["symbol"] == "005930"
        assert data["market"] == "kr"
        assert data["current"] == 72000

    def test_emit_json_list(self, capsys):  # noqa: ANN001
        orders = [_sample_order(), _sample_order()]
        emit(orders, fmt="json", render_text=lambda _: None)
        out = capsys.readouterr().out
        data = json.loads(out)
        assert isinstance(data, list)
        assert len(data) == 2
        assert data[0]["order_id"] == "ORD001"
        assert data[0]["side"] == "buy"

    def test_emit_text_calls_renderer(self) -> None:
        renderer = MagicMock()
        price = _kr_price()
        emit(price, fmt="text", render_text=renderer)
        renderer.assert_called_once_with(price)


# ---------------------------------------------------------------------------
# tables.py tests
# ---------------------------------------------------------------------------

class TestRenderPrice:
    def test_render_price_krw(self, capsys):  # noqa: ANN001
        render_price(_kr_price())
        out = capsys.readouterr().out
        assert "KRW" in out
        assert "72,000 KRW" in out
        assert "005930" in out

    def test_render_price_usd(self, capsys):  # noqa: ANN001
        render_price(_us_price())
        out = capsys.readouterr().out
        assert "$" in out
        assert "189.50" in out
        assert "AAPL" in out


class TestRenderBars:
    def test_render_bars_empty(self, capsys):  # noqa: ANN001
        render_bars([])
        out = capsys.readouterr().out
        assert "No bars returned." in out

    def test_render_bars_with_data(self, capsys):  # noqa: ANN001
        bars = [
            Bar(
                timestamp=datetime(2026, 1, 15, 9, 0, 0),
                open=100.0,
                high=105.0,
                low=99.0,
                close=103.0,
                volume=5000,
            ),
        ]
        render_bars(bars)
        out = capsys.readouterr().out
        assert "103.00" in out
        assert "5,000" in out


class TestRenderOrderbook:
    def test_render_orderbook(self, capsys):  # noqa: ANN001
        ob = OrderBook(
            symbol="005930",
            market=Market.KR,
            asks=[OrderLevel(price=72100.0, volume=500), OrderLevel(price=72200.0, volume=300)],
            bids=[OrderLevel(price=71900.0, volume=400), OrderLevel(price=71800.0, volume=600)],
            total_ask_volume=800,
            total_bid_volume=1000,
        )
        render_orderbook(ob)
        out = capsys.readouterr().out
        assert "72,100.00" in out
        assert "71,900.00" in out
        assert "Ask" in out
        assert "Bid" in out
        assert "800" in out
        assert "1,000" in out


class TestRenderBalance:
    def test_render_balance_empty(self, capsys):  # noqa: ANN001
        balance = Balance(
            market=Market.KR,
            positions=[],
            available_cash=1000000.0,
            total_value=1000000.0,
        )
        render_balance(balance)
        out = capsys.readouterr().out
        assert "No positions." in out

    def test_render_balance_with_positions(self, capsys):  # noqa: ANN001
        pos = Position(
            symbol="005930",
            name="Samsung Electronics",
            market=Market.KR,
            qty=100,
            avg_price=70000.0,
            current_price=72000.0,
            pnl=200000.0,
            pnl_pct=2.86,
            market_value=7200000.0,
        )
        balance = Balance(
            market=Market.KR,
            positions=[pos],
            available_cash=3000000.0,
            total_value=10200000.0,
        )
        render_balance(balance)
        out = capsys.readouterr().out
        assert "005930" in out
        assert "Samsung Electronics" in out
        assert "100" in out
        assert "Available Cash" in out


class TestRenderOrders:
    def test_render_orders_empty(self, capsys):  # noqa: ANN001
        render_orders([])
        out = capsys.readouterr().out
        assert "No orders." in out

    def test_render_orders_with_data(self, capsys):  # noqa: ANN001
        render_orders([_sample_order()])
        out = capsys.readouterr().out
        assert "ORD001" in out
        assert "buy" in out
        assert "filled" in out


