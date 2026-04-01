"""US stock API mapping tests."""

from __future__ import annotations

import httpx

from kis_cli.api.client import KisClient
from kis_cli.api.types import Market, OrderSide, OrderStatus, OrderType
from kis_cli.api.us_stock import (
    _status_from_pending_row,
    buy,
    cancel,
    get_price,
    get_volume_ranking,
    sell,
)


def test_get_price_parses_snapshot(config, mock_auth) -> None:
    payload = {
        "rt_cd": "0",
        "output": {
            "curr": "USD",
            "open": "180.50",
            "high": "183.20",
            "low": "179.80",
            "last": "182.35",
            "base": "180.20",
            "tvol": "45234567",
        },
    }
    client = KisClient(
        config,
        auth=mock_auth,
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )

    result = get_price(client, "AAPL", exchange="NASD")

    assert result.current == 182.35
    assert result.change > 0
    assert result.currency == "USD"


def test_get_volume_ranking_includes_required_price_range_params(config, mock_auth) -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["prc1"] = request.url.params.get("PRC1", "")
        captured["prc2"] = request.url.params.get("PRC2", "")
        captured["excd"] = request.url.params.get("EXCD", "")
        return httpx.Response(
            200,
            json={
                "rt_cd": "0",
                "output2": [
                    {
                        "rank": "1",
                        "symb": "AAPL",
                        "name": "Apple Inc",
                        "last": "195.00",
                        "diff": "5.00",
                        "rate": "2.63",
                        "tvol": "55000000",
                        "tamt": "10725000000",
                    }
                ],
            },
        )

    client = KisClient(config, auth=mock_auth, transport=httpx.MockTransport(handler))

    items = get_volume_ranking(client, exchange="NASD", count=1)

    assert captured["path"] == "/uapi/overseas-stock/v1/ranking/trade-vol"
    assert captured["excd"] == "NAS"
    assert captured["prc1"] == ""
    assert captured["prc2"] == ""
    assert items[0].symbol == "AAPL"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_HASHKEY_RESPONSE = {"rt_cd": "0", "HASH": "fake-hashkey"}

_ORDER_OUTPUT = {"rt_cd": "0", "output": {"ODNO": "US00012345", "ORD_TMD": "093000"}}

_PRICE_OUTPUT = {
    "rt_cd": "0",
    "output": {
        "curr": "USD",
        "open": "180.50",
        "high": "184.00",
        "low": "179.80",
        "last": "183.50",
        "base": "180.20",
        "tvol": "45000000",
    },
}

_BALANCE_OUTPUT = {
    "rt_cd": "0",
    "output1": [
        {
            "ovrs_pdno": "AAPL",
            "ovrs_item_name": "APPLE INC",
            "ovrs_cblc_qty": "15",
            "pchs_avg_pric": "175.00",
            "now_pric2": "183.50",
            "frcr_evlu_pfls_amt": "127.50",
            "evlu_pfls_rt": "4.86",
            "ovrs_stck_evlu_amt": "2752.50",
            "ovrs_excg_cd": "NASD",
            "tr_crcy_cd": "USD",
        },
    ],
    "output2": {"tot_evlu_pfls_amt": "127.50"},
}


def _us_post_transport(routes: dict[str, dict]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if "/hashkey" in str(request.url):
            return httpx.Response(200, json=_HASHKEY_RESPONSE)
        for path_fragment, response_json in routes.items():
            if path_fragment in str(request.url):
                return httpx.Response(200, json=response_json)
        return httpx.Response(404, json={"rt_cd": "1", "msg1": "not found"})

    return httpx.MockTransport(handler)


def _us_multi_transport(responses: list[dict]) -> httpx.MockTransport:
    call_index = {"i": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if "/hashkey" in str(request.url):
            return httpx.Response(200, json=_HASHKEY_RESPONSE)
        idx = call_index["i"]
        call_index["i"] += 1
        return httpx.Response(200, json=responses[idx])

    return httpx.MockTransport(handler)


# ---------------------------------------------------------------------------
# buy tests
# ---------------------------------------------------------------------------


def test_buy_with_qty_and_price(config, mock_auth) -> None:
    transport = _us_post_transport({"trading/order": _ORDER_OUTPUT})
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = buy(client, "AAPL", qty=5, price=183.50)

    assert order.order_id == "US00012345"
    assert order.symbol == "AAPL"
    assert order.market == Market.US
    assert order.side == OrderSide.BUY
    assert order.order_type == OrderType.LIMIT
    assert order.qty == 5
    assert order.price == 183.50
    assert order.status == OrderStatus.PENDING
    assert order.exchange == "NASD"


def test_buy_without_price(config, mock_auth) -> None:
    transport = _us_multi_transport([_PRICE_OUTPUT, _ORDER_OUTPUT])
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = buy(client, "AAPL", qty=3)

    assert order.qty == 3
    assert order.price == 183.50
    assert order.side == OrderSide.BUY


# ---------------------------------------------------------------------------
# sell tests
# ---------------------------------------------------------------------------


def test_sell_with_qty(config, mock_auth) -> None:
    # sell fetches price when price=None, so we need price + order responses
    transport = _us_multi_transport([_PRICE_OUTPUT, _ORDER_OUTPUT])
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = sell(client, "AAPL", qty=5)

    assert order.order_id == "US00012345"
    assert order.symbol == "AAPL"
    assert order.side == OrderSide.SELL
    assert order.qty == 5
    assert order.status == OrderStatus.PENDING


# ---------------------------------------------------------------------------
# cancel test
# ---------------------------------------------------------------------------


def test_cancel(config, mock_auth) -> None:
    transport = _us_post_transport({"order-rvsecncl": _ORDER_OUTPUT})
    client = KisClient(config, auth=mock_auth, transport=transport)

    result = cancel(client, "US00012345", "AAPL")

    assert result["status"] == "cancelled"
    assert result["ticker"] == "AAPL"
    assert result["order_id"] == "US00012345"


# ---------------------------------------------------------------------------
# Order status parsing (US-specific _status_from_pending_row)
# ---------------------------------------------------------------------------


def test_us_status_filled() -> None:
    assert _status_from_pending_row(qty=10, filled_qty=10, remaining_qty=0) == OrderStatus.FILLED


def test_us_status_pending() -> None:
    assert _status_from_pending_row(qty=10, filled_qty=0, remaining_qty=10) == OrderStatus.PENDING


def test_us_status_partial() -> None:
    assert _status_from_pending_row(qty=10, filled_qty=5, remaining_qty=5) == OrderStatus.PARTIAL
