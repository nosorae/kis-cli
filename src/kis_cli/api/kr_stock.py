"""Domestic stock REST operations."""

from __future__ import annotations

from datetime import datetime
from math import floor
from typing import TYPE_CHECKING, Any

import pandas as pd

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
    RankingItem,
)
from kis_cli.core.market_time import KST

if TYPE_CHECKING:
    from collections.abc import Sequence

    from kis_cli.api.client import KisClient


def _to_float(value: Any) -> float:
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text or text == "None":
        return 0.0
    return float(text)


def _to_int(value: Any) -> int:
    return int(_to_float(value))


def _side_from_text(raw: str) -> OrderSide:
    lowered = raw.lower()
    if "매수" in raw or "buy" in lowered:
        return OrderSide.BUY
    return OrderSide.SELL


def _side_from_code_or_text(raw_code: str, raw_text: str) -> OrderSide:
    code = str(raw_code).strip()
    if code == "02":
        return OrderSide.BUY
    if code == "01":
        return OrderSide.SELL
    return _side_from_text(raw_text)


def _order_type_from_text(raw: str, price: float | None) -> OrderType:
    lowered = raw.lower()
    if "시장" in raw or "market" in lowered or price is None:
        return OrderType.MARKET
    return OrderType.LIMIT


def _status_from_order(
    qty: int,
    filled_qty: int,
    remaining_qty: int,
    raw_status: str,
) -> OrderStatus:
    if "거부" in raw_status or "reject" in raw_status.lower():
        return OrderStatus.REJECTED
    if "취소" in raw_status:
        return OrderStatus.CANCELLED
    if remaining_qty <= 0 and filled_qty <= 0:
        return OrderStatus.CANCELLED
    if filled_qty <= 0:
        return OrderStatus.PENDING
    if filled_qty >= qty:
        return OrderStatus.FILLED
    return OrderStatus.PARTIAL


def _status_from_cancelable_qty(qty: int, filled_qty: int, cancelable_qty: int) -> OrderStatus:
    if cancelable_qty <= 0 and filled_qty <= 0:
        return OrderStatus.CANCELLED
    if cancelable_qty <= 0 and filled_qty >= qty:
        return OrderStatus.FILLED
    if filled_qty <= 0:
        return OrderStatus.PENDING
    if filled_qty >= qty:
        return OrderStatus.FILLED
    return OrderStatus.PARTIAL


def _account_body(client: KisClient) -> dict[str, str]:
    return {
        "CANO": client.config.account_number,
        "ACNT_PRDT_CD": client.config.account_product_code,
    }


def _get_cancelable_orders(client: KisClient) -> list[Order]:
    payload = client.get(
        "/uapi/domestic-stock/v1/trading/inquire-psbl-rvsecncl",
        tr_id="TTTC0084R",
        params={
            **_account_body(client),
            "CTX_AREA_FK100": "",
            "CTX_AREA_NK100": "",
            "INQR_DVSN_1": "0",
            "INQR_DVSN_2": "0",
        },
    )

    rows = payload.get("output", [])
    orders: list[Order] = []
    if not isinstance(rows, list):
        return orders

    for row in rows:
        order_id = str(row.get("odno", "")).strip()
        if not order_id:
            continue
        qty = _to_int(row.get("ord_qty"))
        filled_qty = _to_int(row.get("tot_ccld_qty"))
        cancelable_qty = _to_int(row.get("psbl_qty"))
        if cancelable_qty <= 0:
            continue
        price = _to_float(row.get("ord_unpr"))
        raw_status = str(row.get("rvse_cncl_dvsn_name", ""))
        orders.append(
            Order(
                order_id=order_id,
                symbol=str(row.get("pdno", "")),
                market=Market.KR,
                side=_side_from_code_or_text(
                    str(row.get("sll_buy_dvsn_cd", "")),
                    raw_status,
                ),
                order_type=_order_type_from_text(str(row.get("ord_dvsn_name", "")), price or None),
                qty=qty,
                price=price if price > 0 else None,
                status=_status_from_cancelable_qty(qty, filled_qty, cancelable_qty),
                filled_qty=filled_qty,
                filled_price=None,
                name=str(row.get("prdt_name", "")) or None,
                order_time=str(row.get("ord_tmd", "")) or None,
                raw_status=raw_status,
            ),
        )
    return orders


def _resample_bars(bars: Sequence[Bar], interval: int) -> list[Bar]:
    if interval <= 1 or not bars:
        return list(bars)

    frame = pd.DataFrame(
        {
            "timestamp": [bar.timestamp for bar in bars],
            "open": [bar.open for bar in bars],
            "high": [bar.high for bar in bars],
            "low": [bar.low for bar in bars],
            "close": [bar.close for bar in bars],
            "volume": [bar.volume for bar in bars],
        },
    ).set_index("timestamp")

    aggregated = frame.resample(f"{interval}min", label="right", closed="right").agg(
        {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        },
    )
    aggregated = aggregated.dropna(subset=["open", "high", "low", "close"])
    return [
        Bar(
            timestamp=pd.Timestamp(str(index)).to_pydatetime(),
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=int(row["volume"]),
        )
        for index, row in aggregated.iterrows()
    ]


def get_volume_ranking(client: KisClient, count: int = 20) -> list[RankingItem]:
    """Fetch KR stocks ranked by trading volume."""
    payload = client.get(
        "/uapi/domestic-stock/v1/quotations/volume-rank",
        tr_id="FHPST01710000",
        params={
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_COND_SCR_DIV_CODE": "20171",
            "FID_INPUT_ISCD": "0000",
            "FID_DIV_CLS_CODE": "0",
            "FID_BLNG_CLS_CODE": "0",
            "FID_TRGT_CLS_CODE": "111111111",
            "FID_TRGT_EXLS_CLS_CODE": "0000000000",
            "FID_INPUT_PRICE_1": "",
            "FID_INPUT_PRICE_2": "",
            "FID_VOL_CNT": "",
            "FID_INPUT_DATE_1": "",
        },
    )
    return _parse_kr_ranking(payload.get("output", []), count)


def get_fluctuation_ranking(
    client: KisClient, count: int = 20, *, direction: str = "up"
) -> list[RankingItem]:
    """Fetch KR stocks ranked by price change rate.

    Args:
        direction: "up" for top gainers, "down" for top losers.
    """
    payload = client.get(
        "/uapi/domestic-stock/v1/ranking/fluctuation",
        tr_id="FHPST01700000",
        params={
            "fid_cond_mrkt_div_code": "J",
            "fid_cond_scr_div_code": "20170",
            "fid_input_iscd": "0000",
            "fid_rank_sort_cls_code": "0",
            "fid_input_cnt_1": str(count),
            "fid_prc_cls_code": "0",
            "fid_input_price_1": "",
            "fid_input_price_2": "",
            "fid_vol_cnt": "",
            "fid_trgt_cls_code": "111111111",
            "fid_trgt_exls_cls_code": "0000000000",
            "fid_div_cls_code": "0",
            "fid_rsfl_rate1": "" if direction == "up" else "",
            "fid_rsfl_rate2": "" if direction == "up" else "",
        },
    )
    return _parse_kr_ranking(payload.get("output", []), count)


def _parse_kr_ranking(rows: list[dict], count: int) -> list[RankingItem]:
    if not isinstance(rows, list):
        return []
    items: list[RankingItem] = []
    for row in rows[:count]:
        symbol = str(row.get("mksc_shrn_iscd") or row.get("stck_shrn_iscd", "")).strip()
        if not symbol:
            continue
        sign = str(row.get("prdy_vrss_sign", ""))
        change = _to_float(row.get("prdy_vrss"))
        if sign in ("4", "5"):
            change = -abs(change)
        items.append(
            RankingItem(
                rank=_to_int(row.get("data_rank", 0)),
                symbol=symbol,
                name=str(row.get("hts_kor_isnm", symbol)),
                market=Market.KR,
                current=_to_float(row.get("stck_prpr")),
                change=change,
                change_pct=_to_float(row.get("prdy_ctrt")),
                volume=_to_int(row.get("acml_vol")),
                trade_amount=_to_float(row.get("acml_tr_pbmn")) or None,
                currency="KRW",
            ),
        )
    return items


def get_price(client: KisClient, symbol: str) -> Price:
    payload = client.get(
        "/uapi/domestic-stock/v1/quotations/inquire-price",
        tr_id="FHKST01010100",
        params={"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": symbol},
    )
    output = payload["output"]
    return Price(
        symbol=symbol,
        name=str(output.get("hts_kor_isnm", symbol)),
        market=Market.KR,
        current=_to_float(output.get("stck_prpr")),
        change=_to_float(output.get("prdy_vrss")),
        change_pct=_to_float(output.get("prdy_ctrt")),
        volume=_to_int(output.get("acml_vol")),
        open=_to_float(output.get("stck_oprc")),
        high=_to_float(output.get("stck_hgpr")),
        low=_to_float(output.get("stck_lwpr")),
        currency="KRW",
    )


def get_bars(client: KisClient, symbol: str, interval: int = 1, count: int = 30) -> list[Bar]:
    fetch_count = min(max(count * max(interval, 1), count), 30)
    payload = client.get(
        "/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice",
        tr_id="FHKST03010200",
        params={
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_ETC_CLS_CODE": "",
            "FID_INPUT_HOUR_1": datetime.now(KST).strftime("%H%M%S"),
            "FID_INPUT_ISCD": symbol,
            "FID_PW_DATA_INCU_YN": "Y",
        },
    )

    rows = payload.get("output2", [])
    if not isinstance(rows, list):
        return []

    bars = [
        Bar(
            timestamp=datetime.strptime(
                f"{row['stck_bsop_date']}{row['stck_cntg_hour']}",
                "%Y%m%d%H%M%S",
            ).replace(tzinfo=KST),
            open=_to_float(row.get("stck_oprc")),
            high=_to_float(row.get("stck_hgpr")),
            low=_to_float(row.get("stck_lwpr")),
            close=_to_float(row.get("stck_prpr")),
            volume=_to_int(row.get("cntg_vol")),
        )
        for row in rows[:fetch_count]
    ]
    bars = list(reversed(bars))
    bars = _resample_bars(bars, interval)
    return bars[-count:]


def get_orderbook(client: KisClient, symbol: str) -> OrderBook:
    payload = client.get(
        "/uapi/domestic-stock/v1/quotations/inquire-asking-price-exp-ccn",
        tr_id="FHKST01010200",
        params={"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": symbol},
    )
    output = payload["output1"]
    asks = [
        OrderLevel(
            price=_to_float(output.get(f"askp{level}")),
            volume=_to_int(output.get(f"askp_rsqn{level}")),
        )
        for level in range(1, 11)
    ]
    bids = [
        OrderLevel(
            price=_to_float(output.get(f"bidp{level}")),
            volume=_to_int(output.get(f"bidp_rsqn{level}")),
        )
        for level in range(1, 11)
    ]
    return OrderBook(
        symbol=symbol,
        market=Market.KR,
        asks=asks,
        bids=bids,
        total_ask_volume=_to_int(output.get("total_askp_rsqn")),
        total_bid_volume=_to_int(output.get("total_bidp_rsqn")),
    )


def get_balance(client: KisClient) -> Balance:
    payload = client.get(
        "/uapi/domestic-stock/v1/trading/inquire-balance",
        tr_id="TTTC8434R",
        params={
            **_account_body(client),
            "AFHR_FLPR_YN": "N",
            "OFL_YN": "",
            "INQR_DVSN": "02",
            "UNPR_DVSN": "01",
            "FUND_STTL_ICLD_YN": "N",
            "FNCG_AMT_AUTO_RDPT_YN": "N",
            "PRCS_DVSN": "01",
            "CTX_AREA_FK100": "",
            "CTX_AREA_NK100": "",
        },
    )

    positions: list[Position] = []
    rows = payload.get("output1", [])
    if isinstance(rows, list):
        for row in rows:
            symbol = str(row.get("pdno", "")).strip()
            qty = _to_int(row.get("hldg_qty"))
            if not symbol or qty <= 0:
                continue
            positions.append(
                Position(
                    symbol=symbol,
                    name=str(row.get("prdt_name", symbol)),
                    market=Market.KR,
                    qty=qty,
                    avg_price=_to_float(row.get("pchs_avg_pric")),
                    current_price=_to_float(row.get("prpr")),
                    pnl=_to_float(row.get("evlu_pfls_amt")),
                    pnl_pct=_to_float(row.get("evlu_pfls_rt")),
                    market_value=_to_float(row.get("evlu_amt")),
                    currency="KRW",
                ),
            )

    summary_rows = payload.get("output2", [])
    summary = summary_rows[0] if isinstance(summary_rows, list) and summary_rows else {}
    return Balance(
        market=Market.KR,
        positions=positions,
        available_cash=_to_float(summary.get("dnca_tot_amt")),
        total_value=_to_float(summary.get("tot_evlu_amt")),
        net_asset=_to_float(summary.get("nass_amt")),
        currency="KRW",
    )


def get_orders(client: KisClient, pending_only: bool = False) -> list[Order]:
    if pending_only:
        return _get_cancelable_orders(client)

    today = datetime.now(KST).strftime("%Y%m%d")
    payload = client.get(
        "/uapi/domestic-stock/v1/trading/inquire-daily-ccld",
        tr_id="TTTC0081R",
        params={
            **_account_body(client),
            "INQR_STRT_DT": today,
            "INQR_END_DT": today,
            "SLL_BUY_DVSN_CD": "00",
            "INQR_DVSN": "00",
            "PDNO": "",
            "CCLD_DVSN": "00",
            "ORD_GNO_BRNO": "",
            "ODNO": "",
            "INQR_DVSN_3": "00",
            "INQR_DVSN_1": "",
            "CTX_AREA_FK100": "",
            "CTX_AREA_NK100": "",
        },
    )

    rows = payload.get("output1", [])
    orders: list[Order] = []
    if not isinstance(rows, list):
        return orders

    for row in rows:
        order_id = str(row.get("odno", "")).strip()
        if not order_id:
            continue
        qty = _to_int(row.get("ord_qty"))
        filled_qty = _to_int(row.get("tot_ccld_qty"))
        remaining_qty = _to_int(row.get("rmn_qty"))
        price = _to_float(row.get("ord_unpr"))
        raw_status = str(row.get("sll_buy_dvsn_cd_name", ""))
        orders.append(
            Order(
                order_id=order_id,
                symbol=str(row.get("pdno", "")),
                market=Market.KR,
                side=_side_from_text(raw_status),
                order_type=_order_type_from_text(str(row.get("ord_dvsn_name", "")), price or None),
                qty=qty,
                price=price if price > 0 else None,
                status=_status_from_order(qty, filled_qty, remaining_qty, raw_status),
                filled_qty=filled_qty,
                filled_price=_to_float(row.get("avg_prvs")) or None,
                name=str(row.get("prdt_name", "")) or None,
                order_time=str(row.get("ord_tmd", "")) or None,
                raw_status=raw_status,
            ),
        )
    return orders


def buy(
    client: KisClient,
    symbol: str,
    *,
    qty: int | None = None,
    price: int | None = None,
    amount: int | None = None,
) -> Order:
    if qty is None and amount is None:
        raise ValueError("either qty or amount is required")
    if qty is not None and amount is not None:
        raise ValueError("qty and amount cannot be used together")
    if amount is not None and qty is None:
        current = get_price(client, symbol).current
        qty = floor(amount / current)
        if qty <= 0:
            raise ValueError(f"{amount:,} KRW is not enough to buy one share of {symbol}")

    order_price = price or 0
    payload = client.post(
        "/uapi/domestic-stock/v1/trading/order-cash",
        tr_id="TTTC0012U",
        body={
            **_account_body(client),
            "PDNO": symbol,
            "ORD_DVSN": "00" if price is not None else "01",
            "ORD_QTY": str(qty),
            "ORD_UNPR": str(order_price),
        },
    )
    assert qty is not None
    output = payload["output"]
    return Order(
        order_id=str(output.get("ODNO", "")),
        symbol=symbol,
        market=Market.KR,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT if price is not None else OrderType.MARKET,
        qty=qty,
        price=float(price) if price is not None else None,
        status=OrderStatus.PENDING,
        filled_qty=0,
        filled_price=None,
        order_time=str(output.get("ORD_TMD", "")) or None,
    )


def sell(
    client: KisClient,
    symbol: str,
    *,
    qty: int | None = None,
    price: int | None = None,
    sell_all: bool = False,
) -> Order:
    if sell_all:
        balance = get_balance(client)
        matches = [position for position in balance.positions if position.symbol == symbol]
        if not matches:
            raise ValueError(f"no position found for {symbol}")
        qty = matches[0].qty

    if qty is None or qty <= 0:
        raise ValueError("qty is required")

    payload = client.post(
        "/uapi/domestic-stock/v1/trading/order-cash",
        tr_id="TTTC0011U",
        body={
            **_account_body(client),
            "PDNO": symbol,
            "ORD_DVSN": "00" if price is not None else "01",
            "ORD_QTY": str(qty),
            "ORD_UNPR": str(price or 0),
        },
    )
    output = payload["output"]
    return Order(
        order_id=str(output.get("ODNO", "")),
        symbol=symbol,
        market=Market.KR,
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT if price is not None else OrderType.MARKET,
        qty=qty,
        price=float(price) if price is not None else None,
        status=OrderStatus.PENDING,
        filled_qty=0,
        filled_price=None,
        order_time=str(output.get("ORD_TMD", "")) or None,
    )


def cancel(client: KisClient, order_id: str, symbol: str) -> dict[str, str]:
    cancelable_orders = _get_cancelable_orders(client)
    symbol_matches = [
        order
        for order in cancelable_orders
        if order.order_id == order_id
        and order.symbol == symbol
        and order.status in {OrderStatus.PENDING, OrderStatus.PARTIAL}
    ]
    if not symbol_matches:
        raise ValueError(f"order {order_id} for {symbol} is not cancelable")

    payload = client.post(
        "/uapi/domestic-stock/v1/trading/order-rvsecncl",
        tr_id="TTTC0013U",
        body={
            **_account_body(client),
            "KRX_FWDG_ORD_ORGNO": "",
            "ORGN_ODNO": order_id,
            "ORD_DVSN": "00",
            "RVSE_CNCL_DVSN_CD": "02",
            "ORD_QTY": "0",
            "ORD_UNPR": "0",
            "QTY_ALL_ORD_YN": "Y",
        },
    )
    output = payload["output"]
    return {
        "status": "cancelled",
        "symbol": symbol,
        "order_id": str(output.get("ODNO", order_id)),
        "order_time": str(output.get("ORD_TMD", "")),
    }
