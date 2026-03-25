"""CLI integration tests exercising full command paths with mocked HTTP."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime

import pytest
from click.testing import CliRunner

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
from kis_cli.cli.main import cli

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


_SAMPLE_PRICE_KR = Price(
    symbol="005930",
    name="삼성전자",
    market=Market.KR,
    current=71200,
    change=1200,
    change_pct=1.72,
    volume=12345678,
    open=70500,
    high=71500,
    low=70200,
    currency="KRW",
)

_SAMPLE_PRICE_US = Price(
    symbol="AAPL",
    name="AAPL",
    market=Market.US,
    current=182.35,
    change=2.15,
    change_pct=1.19,
    volume=45234567,
    open=180.5,
    high=183.2,
    low=179.8,
    currency="USD",
    exchange="NASD",
)

_TS = datetime(2026, 3, 25, 10, 0, 0, tzinfo=UTC)

_SAMPLE_BARS = [
    Bar(timestamp=_TS, open=100.0, high=105.0, low=99.0, close=103.0, volume=5000),
    Bar(timestamp=_TS, open=103.0, high=107.0, low=102.0, close=106.0, volume=6000),
]

_SAMPLE_ORDERBOOK = OrderBook(
    symbol="005930",
    market=Market.KR,
    asks=[OrderLevel(price=71500 - (i * 100), volume=1000 * (i + 1)) for i in range(10)],
    bids=[OrderLevel(price=71000 - (i * 100), volume=2000 * (i + 1)) for i in range(10)],
    total_ask_volume=55000,
    total_bid_volume=110000,
)

_SAMPLE_BALANCE_KR = Balance(
    market=Market.KR,
    positions=[
        Position(
            symbol="005930",
            name="삼성전자",
            market=Market.KR,
            qty=10,
            avg_price=70000.0,
            current_price=71200.0,
            pnl=12000.0,
            pnl_pct=1.71,
            market_value=712000.0,
            currency="KRW",
        ),
    ],
    available_cash=5000000.0,
    total_value=5712000.0,
    net_asset=5712000.0,
    currency="KRW",
)

_SAMPLE_BALANCE_US = Balance(
    market=Market.US,
    positions=[
        Position(
            symbol="AAPL",
            name="AAPL",
            market=Market.US,
            qty=5,
            avg_price=175.0,
            current_price=182.35,
            pnl=36.75,
            pnl_pct=4.2,
            market_value=911.75,
            currency="USD",
            exchange="NASD",
        ),
    ],
    available_cash=0.0,
    total_value=911.75,
    net_asset=None,
    currency="USD",
)

_SAMPLE_ORDER_KR = Order(
    order_id="0001234",
    symbol="005930",
    market=Market.KR,
    side=OrderSide.BUY,
    order_type=OrderType.LIMIT,
    qty=10,
    price=71000.0,
    status=OrderStatus.PENDING,
    filled_qty=0,
    filled_price=None,
    name="삼성전자",
    order_time="100000",
)

_SAMPLE_ORDER_US = Order(
    order_id="0005678",
    symbol="AAPL",
    market=Market.US,
    side=OrderSide.BUY,
    order_type=OrderType.LIMIT,
    qty=5,
    price=180.0,
    status=OrderStatus.PENDING,
    filled_qty=0,
    filled_price=None,
    name="AAPL",
    exchange="NASD",
    order_time="103000",
)


# ---------------------------------------------------------------------------
# 1. auth commands
# ---------------------------------------------------------------------------


class TestAuth:
    def test_auth_help(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["auth", "--help"])
        assert result.exit_code == 0
        assert "token" in result.output.lower()

    def test_auth_status_no_token(self, runner: CliRunner, monkeypatch, tmp_path) -> None:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("KIS_APP_KEY", "test")
        monkeypatch.setenv("KIS_APP_SECRET", "test")
        monkeypatch.setenv("KIS_ACCOUNT_NO", "12345678-01")

        result = runner.invoke(cli, ["auth", "--status", "--format", "json"])

        assert result.exit_code == 0
        assert result.output.strip() == "null"


# ---------------------------------------------------------------------------
# 2. time command
# ---------------------------------------------------------------------------


class TestTime:
    def test_time_json(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["--format", "json", "time"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert "kst" in payload
        assert "est" in payload
        assert "kr_market" in payload
        assert "us_market" in payload

    def test_time_text(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["time"])

        assert result.exit_code == 0
        assert "KST:" in result.output
        assert "EST:" in result.output


# ---------------------------------------------------------------------------
# 3. kr subcommands (monkeypatched)
# ---------------------------------------------------------------------------


def _stub_kr_client(monkeypatch):
    monkeypatch.setattr("kis_cli.cli.kr.build_client", lambda: nullcontext(object()))


class TestKrPrice:
    def test_json_output(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.kr.kr_stock.get_price",
            lambda client, symbol: _SAMPLE_PRICE_KR,
        )

        result = runner.invoke(cli, ["kr", "price", "005930", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert payload["symbol"] == "005930"
        assert payload["current"] == 71200
        assert payload["market"] == "kr"

    def test_text_output(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.kr.kr_stock.get_price",
            lambda client, symbol: _SAMPLE_PRICE_KR,
        )

        result = runner.invoke(cli, ["kr", "price", "005930"])

        assert result.exit_code == 0
        assert "005930" in result.output or "삼성전자" in result.output


class TestKrBars:
    def test_bars_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.kr.kr_stock.get_bars",
            lambda client, symbol, interval=1, count=30: _SAMPLE_BARS,
        )

        result = runner.invoke(
            cli, ["kr", "bars", "005930", "--interval", "1", "--count", "2", "--format", "json"]
        )

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert isinstance(payload, list)
        assert len(payload) == 2
        assert payload[0]["close"] == 103.0


class TestKrOrderbook:
    def test_orderbook_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.kr.kr_stock.get_orderbook",
            lambda client, symbol: _SAMPLE_ORDERBOOK,
        )

        result = runner.invoke(cli, ["kr", "orderbook", "005930", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert len(payload["asks"]) == 10
        assert len(payload["bids"]) == 10
        assert payload["total_ask_volume"] == 55000


class TestKrBalance:
    def test_balance_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.kr.kr_stock.get_balance",
            lambda client: _SAMPLE_BALANCE_KR,
        )

        result = runner.invoke(cli, ["kr", "balance", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert payload["available_cash"] == 5000000.0
        assert len(payload["positions"]) == 1
        assert payload["positions"][0]["symbol"] == "005930"


class TestKrOrders:
    def test_orders_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.kr.kr_stock.get_orders",
            lambda client, pending_only=False: [_SAMPLE_ORDER_KR],
        )

        result = runner.invoke(cli, ["kr", "orders", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert isinstance(payload, list)
        assert payload[0]["order_id"] == "0001234"

    def test_orders_pending_flag(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)
        captured_args: dict = {}

        def fake_get_orders(client, pending_only=False):
            captured_args["pending_only"] = pending_only
            return [_SAMPLE_ORDER_KR]

        monkeypatch.setattr("kis_cli.cli.kr.kr_stock.get_orders", fake_get_orders)

        result = runner.invoke(cli, ["kr", "orders", "--pending", "--format", "json"])

        assert result.exit_code == 0
        assert captured_args["pending_only"] is True


# ---------------------------------------------------------------------------
# 4. us subcommands (monkeypatched)
# ---------------------------------------------------------------------------


def _stub_us_client(monkeypatch):
    monkeypatch.setattr("kis_cli.cli.us.build_client", lambda: nullcontext(object()))


class TestUsPrice:
    def test_json_output(self, runner: CliRunner, monkeypatch) -> None:
        _stub_us_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.us.us_stock.get_price",
            lambda client, ticker, exchange="NASD": _SAMPLE_PRICE_US,
        )

        result = runner.invoke(cli, ["us", "price", "AAPL", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert payload["symbol"] == "AAPL"
        assert payload["current"] == 182.35
        assert payload["exchange"] == "NASD"

    def test_exchange_override(self, runner: CliRunner, monkeypatch) -> None:
        _stub_us_client(monkeypatch)
        captured: dict = {}

        def fake_get_price(client, ticker, exchange="NASD"):
            captured["exchange"] = exchange
            return _SAMPLE_PRICE_US

        monkeypatch.setattr("kis_cli.cli.us.us_stock.get_price", fake_get_price)

        result = runner.invoke(
            cli, ["us", "price", "MSFT", "--exchange", "NYSE", "--format", "json"]
        )

        assert result.exit_code == 0
        assert captured["exchange"] == "NYSE"


class TestUsBars:
    def test_bars_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_us_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.us.us_stock.get_bars",
            lambda client, ticker, exchange="NASD", interval=1, count=30: _SAMPLE_BARS,
        )

        result = runner.invoke(cli, ["us", "bars", "AAPL", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert isinstance(payload, list)
        assert len(payload) == 2


class TestUsBalance:
    def test_balance_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_us_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.us.us_stock.get_balance",
            lambda client: _SAMPLE_BALANCE_US,
        )

        result = runner.invoke(cli, ["us", "balance", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert payload["market"] == "us"
        assert len(payload["positions"]) == 1


class TestUsOrders:
    def test_orders_json(self, runner: CliRunner, monkeypatch) -> None:
        _stub_us_client(monkeypatch)
        monkeypatch.setattr(
            "kis_cli.cli.us.us_stock.get_orders",
            lambda client, pending_only=False, exchange="NASD": [_SAMPLE_ORDER_US],
        )

        result = runner.invoke(cli, ["us", "orders", "--format", "json"])

        assert result.exit_code == 0
        payload = json.loads(result.output)
        assert payload[0]["order_id"] == "0005678"


# ---------------------------------------------------------------------------
# 5. Error cases
# ---------------------------------------------------------------------------


class TestErrorCases:
    def test_kr_buy_missing_qty_and_amount(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)

        result = runner.invoke(cli, ["kr", "buy", "005930", "--confirm", "--format", "json"])

        assert result.exit_code != 0
        assert "qty" in result.output.lower() or "amount" in result.output.lower()

    def test_kr_buy_both_qty_and_amount(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)

        result = runner.invoke(
            cli,
            ["kr", "buy", "005930", "--qty", "10", "--amount", "1000000",
             "--confirm", "--format", "json"],
        )

        assert result.exit_code != 0
        assert "mutually exclusive" in result.output.lower()

    def test_kr_sell_missing_qty_and_all(self, runner: CliRunner, monkeypatch) -> None:
        _stub_kr_client(monkeypatch)

        result = runner.invoke(cli, ["kr", "sell", "005930", "--confirm", "--format", "json"])

        assert result.exit_code != 0
        assert "qty" in result.output.lower() or "all" in result.output.lower()

    def test_us_buy_missing_qty_and_amount(self, runner: CliRunner, monkeypatch) -> None:
        _stub_us_client(monkeypatch)

        result = runner.invoke(cli, ["us", "buy", "AAPL", "--confirm", "--format", "json"])

        assert result.exit_code != 0

    def test_auth_missing_config(self, runner: CliRunner, monkeypatch, tmp_path) -> None:
        """Auth without env vars should fail with a config error."""
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("KIS_APP_KEY", raising=False)
        monkeypatch.delenv("KIS_APP_SECRET", raising=False)
        monkeypatch.delenv("KIS_ACCOUNT_NO", raising=False)

        result = runner.invoke(cli, ["auth", "--status"])

        assert result.exit_code != 0

    def test_kr_subgroup_help(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["kr", "--help"])

        assert result.exit_code == 0
        assert "price" in result.output
        assert "bars" in result.output
        assert "orderbook" in result.output
        assert "balance" in result.output
        assert "orders" in result.output

    def test_us_subgroup_help(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["us", "--help"])

        assert result.exit_code == 0
        assert "price" in result.output
        assert "bars" in result.output
        assert "balance" in result.output
        assert "orders" in result.output

    def test_unknown_command(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["nonexistent"])

        assert result.exit_code != 0

    def test_invalid_format_choice(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["--format", "xml", "time"])

        assert result.exit_code != 0
