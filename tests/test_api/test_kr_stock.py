"""Domestic stock API mapping tests."""

from __future__ import annotations

import httpx
import pytest

from kis_cli.api.client import KisClient
from kis_cli.api.kr_stock import (
    _order_type_from_text,
    _parse_kr_ranking,
    _side_from_text,
    _status_from_order,
    buy,
    cancel,
    get_orderbook,
    get_orders,
    get_price,
    sell,
)
from kis_cli.api.types import Market, OrderSide, OrderStatus, OrderType


def test_get_price_parses_snapshot(config, mock_auth) -> None:
    payload = {
        "rt_cd": "0",
        "output": {
            "hts_kor_isnm": "삼성전자",
            "stck_prpr": "71200",
            "prdy_vrss": "1200",
            "prdy_ctrt": "1.72",
            "acml_vol": "12345678",
            "stck_oprc": "70500",
            "stck_hgpr": "71500",
            "stck_lwpr": "70200",
        },
    }
    client = KisClient(
        config,
        auth=mock_auth,
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )

    result = get_price(client, "005930")

    assert result.current == 71200
    assert result.name == "삼성전자"


def test_get_orderbook_parses_levels(config, mock_auth) -> None:
    payload = {
        "rt_cd": "0",
        "output1": {
            **{f"askp{idx}": str(71500 - (idx - 1) * 100) for idx in range(1, 11)},
            **{f"bidp{idx}": str(71000 - (idx - 1) * 100) for idx in range(1, 11)},
            **{f"askp_rsqn{idx}": str(1000 * idx) for idx in range(1, 11)},
            **{f"bidp_rsqn{idx}": str(2000 * idx) for idx in range(1, 11)},
            "total_askp_rsqn": "55000",
            "total_bidp_rsqn": "110000",
        },
    }
    client = KisClient(
        config,
        auth=mock_auth,
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )

    result = get_orderbook(client, "005930")

    assert len(result.asks) == 10
    assert result.asks[0].price == 71500
    assert result.bids[0].price == 71000


def test_parse_ranking_treats_none_trade_amount_as_missing() -> None:
    rows = [
        {
            "data_rank": "1",
            "stck_shrn_iscd": "005930",
            "hts_kor_isnm": "삼성전자",
            "stck_prpr": "71200",
            "prdy_vrss": "1200",
            "prdy_ctrt": "1.72",
            "acml_vol": "12345678",
            "acml_tr_pbmn": "None",
        }
    ]

    items = _parse_kr_ranking(rows, 20)

    assert len(items) == 1
    assert items[0].symbol == "005930"
    assert items[0].trade_amount is None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_HASHKEY_RESPONSE = {"rt_cd": "0", "HASH": "fake-hashkey"}

_ORDER_OUTPUT = {"rt_cd": "0", "output": {"ODNO": "0001234567", "ORD_TMD": "103000"}}

_PRICE_OUTPUT = {
    "rt_cd": "0",
    "output": {
        "hts_kor_isnm": "삼성전자",
        "stck_prpr": "71000",
        "prdy_vrss": "1000",
        "prdy_ctrt": "1.43",
        "acml_vol": "9999999",
        "stck_oprc": "70000",
        "stck_hgpr": "71500",
        "stck_lwpr": "69500",
    },
}

_BALANCE_OUTPUT = {
    "rt_cd": "0",
    "output1": [
        {
            "pdno": "005930",
            "prdt_name": "삼성전자",
            "hldg_qty": "20",
            "pchs_avg_pric": "70000",
            "prpr": "71000",
            "evlu_pfls_amt": "20000",
            "evlu_pfls_rt": "1.43",
            "evlu_amt": "1420000",
        },
    ],
    "output2": [{"dnca_tot_amt": "5000000", "tot_evlu_amt": "6420000", "nass_amt": "6420000"}],
}


def _kr_post_transport(routes: dict[str, dict]) -> httpx.MockTransport:
    """Return a transport that routes by URL path, with hashkey handled."""

    def handler(request: httpx.Request) -> httpx.Response:
        if "/hashkey" in str(request.url):
            return httpx.Response(200, json=_HASHKEY_RESPONSE)
        for path_fragment, response_json in routes.items():
            if path_fragment in str(request.url):
                return httpx.Response(200, json=response_json)
        return httpx.Response(404, json={"rt_cd": "1", "msg1": "not found"})

    return httpx.MockTransport(handler)


def _kr_multi_transport(responses: list[dict]) -> httpx.MockTransport:
    """Return a transport that yields responses in order, handling hashkey transparently."""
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


def test_buy_with_qty(config, mock_auth) -> None:
    transport = _kr_post_transport({"order-cash": _ORDER_OUTPUT})
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = buy(client, "005930", qty=10, price=71000)

    assert order.order_id == "0001234567"
    assert order.symbol == "005930"
    assert order.market == Market.KR
    assert order.side == OrderSide.BUY
    assert order.order_type == OrderType.LIMIT
    assert order.qty == 10
    assert order.price == 71000.0
    assert order.status == OrderStatus.PENDING
    assert order.filled_qty == 0


def test_buy_with_amount(config, mock_auth) -> None:
    transport = _kr_multi_transport([_PRICE_OUTPUT, _ORDER_OUTPUT])
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = buy(client, "005930", amount=100000)

    # 100000 / 71000 = 1.408 → floor = 1
    assert order.qty == 1
    assert order.side == OrderSide.BUY
    assert order.order_type == OrderType.MARKET


def test_buy_qty_and_amount_conflict(config, mock_auth) -> None:
    transport = _kr_post_transport({})
    client = KisClient(config, auth=mock_auth, transport=transport)

    with pytest.raises(ValueError, match="qty and amount cannot be used together"):
        buy(client, "005930", qty=10, amount=100000)


# ---------------------------------------------------------------------------
# sell tests
# ---------------------------------------------------------------------------


def test_sell_with_qty(config, mock_auth) -> None:
    transport = _kr_post_transport({"order-cash": _ORDER_OUTPUT})
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = sell(client, "005930", qty=5, price=72000)

    assert order.order_id == "0001234567"
    assert order.symbol == "005930"
    assert order.side == OrderSide.SELL
    assert order.order_type == OrderType.LIMIT
    assert order.qty == 5
    assert order.price == 72000.0
    assert order.status == OrderStatus.PENDING


def test_sell_all(config, mock_auth) -> None:
    transport = _kr_multi_transport([_BALANCE_OUTPUT, _ORDER_OUTPUT])
    client = KisClient(config, auth=mock_auth, transport=transport)

    order = sell(client, "005930", sell_all=True)

    assert order.qty == 20
    assert order.side == OrderSide.SELL
    assert order.order_type == OrderType.MARKET


# ---------------------------------------------------------------------------
# cancel test
# ---------------------------------------------------------------------------


def test_cancel(config, mock_auth) -> None:
    transport = _kr_multi_transport(
        [
            {
                "rt_cd": "0",
                "output": [
                    {
                        "odno": "0001234567",
                        "pdno": "005930",
                        "prdt_name": "삼성전자",
                        "sll_buy_dvsn_cd": "02",
                        "ord_dvsn_name": "지정가",
                        "ord_qty": "1",
                        "ord_unpr": "71000",
                        "ord_tmd": "103000",
                        "tot_ccld_qty": "0",
                        "psbl_qty": "1",
                        "rvse_cncl_dvsn_name": "",
                    }
                ],
            },
            _ORDER_OUTPUT,
        ]
    )
    client = KisClient(config, auth=mock_auth, transport=transport)

    result = cancel(client, "0001234567", "005930")

    assert result["status"] == "cancelled"
    assert result["symbol"] == "005930"
    assert result["order_id"] == "0001234567"


# ---------------------------------------------------------------------------
# Order status / side / type parsing
# ---------------------------------------------------------------------------


def test_side_from_text_buy() -> None:
    assert _side_from_text("매수") == OrderSide.BUY


def test_side_from_text_sell() -> None:
    assert _side_from_text("매도") == OrderSide.SELL


def test_order_type_from_text_limit() -> None:
    assert _order_type_from_text("지정가", 71000.0) == OrderType.LIMIT


def test_order_type_from_text_market() -> None:
    assert _order_type_from_text("시장가", None) == OrderType.MARKET


def test_status_filled() -> None:
    assert _status_from_order(10, 10, 0, "") == OrderStatus.FILLED


def test_status_pending() -> None:
    assert _status_from_order(10, 0, 10, "") == OrderStatus.PENDING


def test_status_partial() -> None:
    assert _status_from_order(10, 5, 5, "") == OrderStatus.PARTIAL


def test_status_cancelled_when_remaining_qty_is_zero() -> None:
    assert _status_from_order(10, 0, 0, "현금매수") == OrderStatus.CANCELLED


def test_get_orders_pending_only_requests_unfilled_rows(config, mock_auth) -> None:
    captured_query: dict[str, str] = {}

    payload = {
        "rt_cd": "0",
        "output": [
            {
                "odno": "0000000002",
                "pdno": "005930",
                "prdt_name": "삼성전자",
                "sll_buy_dvsn_cd": "02",
                "ord_qty": "1",
                "tot_ccld_qty": "1",
                "psbl_qty": "0",
                "ord_unpr": "71000",
                "rvse_cncl_dvsn_name": "",
                "ord_dvsn_name": "지정가",
                "ord_tmd": "090100",
            },
            {
                "odno": "0000000001",
                "pdno": "005930",
                "prdt_name": "삼성전자",
                "sll_buy_dvsn_cd": "02",
                "ord_qty": "1",
                "tot_ccld_qty": "0",
                "psbl_qty": "1",
                "ord_unpr": "70000",
                "rvse_cncl_dvsn_name": "",
                "ord_dvsn_name": "지정가",
                "ord_tmd": "090000",
            },
        ],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        captured_query.update(dict(request.url.params))
        return httpx.Response(200, json=payload)

    client = KisClient(config, auth=mock_auth, transport=httpx.MockTransport(handler))

    orders = get_orders(client, pending_only=True)

    assert captured_query["INQR_DVSN_1"] == "0"
    assert captured_query["INQR_DVSN_2"] == "0"
    assert [order.order_id for order in orders] == ["0000000001"]
    assert orders[0].status == OrderStatus.PENDING


def test_get_orders_marks_cancelled_original_rows(config, mock_auth) -> None:
    payload = {
        "rt_cd": "0",
        "output1": [
            {
                "odno": "0000000003",
                "pdno": "005930",
                "prdt_name": "삼성전자",
                "ord_qty": "1",
                "tot_ccld_qty": "0",
                "rmn_qty": "0",
                "ord_unpr": "150000",
                "avg_prvs": "0",
                "sll_buy_dvsn_cd_name": "현금매수",
                "ord_dvsn_name": "지정가",
                "ord_tmd": "091000",
            }
        ],
    }
    client = KisClient(
        config,
        auth=mock_auth,
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )

    orders = get_orders(client)

    assert orders[0].status == OrderStatus.CANCELLED


def test_cancel_raises_when_order_is_not_cancelable(config, mock_auth) -> None:
    payload = {"rt_cd": "0", "output": []}
    client = KisClient(
        config,
        auth=mock_auth,
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )

    with pytest.raises(ValueError, match="not cancelable"):
        cancel(client, "0001234567", "005930")
