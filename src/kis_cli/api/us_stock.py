"""US and overseas stock REST operations."""

from __future__ import annotations

from datetime import datetime
from math import floor
from typing import TYPE_CHECKING, Any

from kis_cli.api.types import (
    Balance,
    Bar,
    Market,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    Price,
    RankingItem,
)
from kis_cli.core.market_time import KST

if TYPE_CHECKING:
    from kis_cli.api.client import KisClient

PRICE_EXCHANGE_CODES = {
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

CURRENCY_BY_EXCHANGE = {
    "NASD": "USD",
    "NYSE": "USD",
    "AMEX": "USD",
    "SEHK": "HKD",
    "SHAA": "CNY",
    "SZAA": "CNY",
    "TKSE": "JPY",
    "HASE": "VND",
    "VNSE": "VND",
}


def _to_float(value: Any) -> float:
    text = str(value).strip()
    if not text or text == "None":
        return 0.0
    return float(text)


def _to_int(value: Any) -> int:
    return int(_to_float(value))


def normalize_exchange(exchange: str) -> str:
    normalized = exchange.strip().upper()
    if normalized not in PRICE_EXCHANGE_CODES:
        raise ValueError(f"unsupported exchange: {exchange}")
    return normalized


def _account_body(client: KisClient) -> dict[str, str]:
    return {
        "CANO": client.config.account_number,
        "ACNT_PRDT_CD": client.config.account_product_code,
    }



def _status_from_pending_row(qty: int, filled_qty: int, remaining_qty: int) -> OrderStatus:
    if remaining_qty <= 0 and filled_qty >= qty:
        return OrderStatus.FILLED
    if filled_qty <= 0:
        return OrderStatus.PENDING
    return OrderStatus.PARTIAL


RANKING_EXCHANGE_CODES = {
    "NASD": "NAS",
    "NYSE": "NYS",
    "AMEX": "AMS",
}


def get_volume_ranking(
    client: KisClient, exchange: str = "NASD", count: int = 20
) -> list[RankingItem]:
    """Fetch US stocks ranked by trading volume."""
    normalized = normalize_exchange(exchange)
    excd = RANKING_EXCHANGE_CODES.get(normalized, PRICE_EXCHANGE_CODES[normalized])
    payload = client.get(
        "/uapi/overseas-stock/v1/ranking/trade-vol",
        tr_id="HHDFS76310010",
        params={
            "AUTH": "",
            "EXCD": excd,
            "NDAY": "0",
            "VOL_RANG": "0",
            "KEYB": "",
            "PRC1": "",
            "PRC2": "",
        },
    )
    return _parse_us_ranking(payload.get("output2", []), normalized, count)


def get_updown_ranking(
    client: KisClient, exchange: str = "NASD", count: int = 20, *, direction: str = "up"
) -> list[RankingItem]:
    """Fetch US stocks ranked by price change rate.

    Args:
        direction: "up" for top gainers, "down" for top losers.
    """
    normalized = normalize_exchange(exchange)
    excd = RANKING_EXCHANGE_CODES.get(normalized, PRICE_EXCHANGE_CODES[normalized])
    payload = client.get(
        "/uapi/overseas-stock/v1/ranking/updown-rate",
        tr_id="HHDFS76290000",
        params={
            "AUTH": "",
            "EXCD": excd,
            "NDAY": "0",
            "GUBN": "1" if direction == "up" else "0",
            "VOL_RANG": "0",
            "KEYB": "",
        },
    )
    return _parse_us_ranking(payload.get("output2", []), normalized, count)


def _parse_us_ranking(rows: list[dict], exchange: str, count: int) -> list[RankingItem]:
    if not isinstance(rows, list):
        return []
    items: list[RankingItem] = []
    for i, row in enumerate(rows[:count]):
        symbol = str(row.get("symb", "")).strip()
        if not symbol:
            continue
        name = str(row.get("name", "")).strip() or str(row.get("ename", "")).strip() or symbol
        sign = str(row.get("sign", ""))
        change = _to_float(row.get("diff"))
        if sign in ("4", "5"):
            change = -abs(change)
        items.append(
            RankingItem(
                rank=_to_int(row.get("rank", i + 1)),
                symbol=symbol,
                name=name,
                market=Market.US,
                current=_to_float(row.get("last")),
                change=change,
                change_pct=_to_float(row.get("rate")),
                volume=_to_int(row.get("tvol")),
                trade_amount=_to_float(row.get("tamt")) or None,
                currency=CURRENCY_BY_EXCHANGE.get(exchange, "USD"),
                exchange=exchange,
            ),
        )
    return items


def get_price(client: KisClient, ticker: str, exchange: str = "NASD") -> Price:
    normalized = normalize_exchange(exchange)
    payload = client.get(
        "/uapi/overseas-price/v1/quotations/price-detail",
        tr_id="HHDFS76200200",
        params={"AUTH": "", "EXCD": PRICE_EXCHANGE_CODES[normalized], "SYMB": ticker.upper()},
    )
    output = payload["output"]
    current = _to_float(output.get("last"))
    base = _to_float(output.get("base"))
    change = current - base
    change_pct = (change / base * 100.0) if base else 0.0
    return Price(
        symbol=ticker.upper(),
        name=ticker.upper(),
        market=Market.US,
        current=current,
        change=change,
        change_pct=change_pct,
        volume=_to_int(output.get("tvol")),
        open=_to_float(output.get("open")),
        high=_to_float(output.get("high")),
        low=_to_float(output.get("low")),
        currency=str(output.get("curr", CURRENCY_BY_EXCHANGE[normalized])),
        exchange=normalized,
    )


def get_bars(
    client: KisClient,
    ticker: str,
    exchange: str = "NASD",
    interval: int = 1,
    count: int = 30,
) -> list[Bar]:
    normalized = normalize_exchange(exchange)
    payload = client.get(
        "/uapi/overseas-price/v1/quotations/inquire-time-itemchartprice",
        tr_id="HHDFS76950200",
        params={
            "AUTH": "",
            "EXCD": PRICE_EXCHANGE_CODES[normalized],
            "SYMB": ticker.upper(),
            "NMIN": str(interval),
            "PINC": "1",
            "NEXT": "",
            "NREC": str(min(max(count, 1), 120)),
            "FILL": "",
            "KEYB": "",
        },
    )

    rows = payload.get("output2", [])
    if not isinstance(rows, list):
        return []

    bars = [
        Bar(
            timestamp=datetime.strptime(
                f"{row['kymd']}{row['khms']}",
                "%Y%m%d%H%M%S",
            ).replace(tzinfo=KST),
            open=_to_float(row.get("open")),
            high=_to_float(row.get("high")),
            low=_to_float(row.get("low")),
            close=_to_float(row.get("last")),
            volume=_to_int(row.get("evol")),
        )
        for row in rows[:count]
    ]
    return list(reversed(bars))


def get_balance(client: KisClient) -> Balance:
    """Fetch US portfolio using inquire-present-balance (CTRP6504R).

    This API works during US market hours, unlike inquire-balance (TTTS3012R)
    which returns empty results while the US market is open.
    """
    payload = client.get(
        "/uapi/overseas-stock/v1/trading/inquire-present-balance",
        tr_id="CTRP6504R",
        params={
            **_account_body(client),
            "WCRC_FRCR_DVSN_CD": "02",
            "NATN_CD": "840",
            "TR_MKET_CD": "00",
            "INQR_DVSN_CD": "00",
        },
    )

    positions: list[Position] = []
    rows = payload.get("output1", [])
    if isinstance(rows, list):
        for row in rows:
            symbol = str(row.get("pdno", "")).strip()
            qty_raw = _to_float(row.get("cblc_qty13"))
            qty = int(qty_raw) if qty_raw == int(qty_raw) else 0
            if not symbol or qty <= 0:
                continue
            exchange = str(row.get("ovrs_excg_cd", "")).strip() or None
            currency = str(row.get("buy_crcy_cd", "")).strip() or None
            positions.append(
                Position(
                    symbol=symbol,
                    name=str(row.get("prdt_name", symbol)),
                    market=Market.US,
                    qty=qty,
                    avg_price=_to_float(row.get("avg_unpr3")),
                    current_price=_to_float(row.get("ovrs_now_pric1")),
                    pnl=_to_float(row.get("evlu_pfls_amt2")),
                    pnl_pct=_to_float(row.get("evlu_pfls_rt1")),
                    market_value=_to_float(row.get("frcr_evlu_amt2")),
                    currency=currency,
                    exchange=exchange,
                ),
            )

    # output2 is a list of currency summaries; find USD entry
    usd_summary: dict = {}
    output2 = payload.get("output2", [])
    if isinstance(output2, list):
        for entry in output2:
            if str(entry.get("crcy_cd", "")).strip() == "USD":
                usd_summary = entry
                break

    available_cash = _to_float(usd_summary.get("frcr_drwg_psbl_amt_1"))

    output3 = payload.get("output3", {})
    if not isinstance(output3, dict):
        output3 = {}
    total_value = _to_float(output3.get("tot_asst_amt"))

    return Balance(
        market=Market.US,
        positions=positions,
        available_cash=available_cash,
        total_value=total_value if total_value else available_cash,
        net_asset=None,
        currency="USD",
    )


def get_orders(
    client: KisClient, pending_only: bool = False, exchange: str = "NASD"
) -> list[Order]:
    del pending_only
    if client.config.is_paper:
        raise ValueError("US pending order lookup is not supported by KIS virtual trading")

    normalized = normalize_exchange(exchange)
    payload = client.get(
        "/uapi/overseas-stock/v1/trading/inquire-nccs",
        tr_id="TTTS3018R",
        params={
            **_account_body(client),
            "OVRS_EXCG_CD": normalized,
            "SORT_SQN": "DS",
            "CTX_AREA_FK200": "",
            "CTX_AREA_NK200": "",
        },
    )

    rows = payload.get("output", [])
    if not isinstance(rows, list):
        return []

    orders: list[Order] = []
    for row in rows:
        order_id = str(row.get("odno", "")).strip()
        if not order_id:
            continue
        qty = _to_int(row.get("ft_ord_qty"))
        filled_qty = _to_int(row.get("ft_ccld_qty"))
        remaining_qty = _to_int(row.get("nccs_qty"))
        price = _to_float(row.get("ft_ord_unpr3"))
        orders.append(
            Order(
                order_id=order_id,
                symbol=str(row.get("pdno", "")),
                market=Market.US,
                side=OrderSide.BUY
                if "매수" in str(row.get("sll_buy_dvsn_cd_name", ""))
                else OrderSide.SELL,
                order_type=OrderType.LIMIT,
                qty=qty,
                price=price if price > 0 else None,
                status=_status_from_pending_row(qty, filled_qty, remaining_qty),
                filled_qty=filled_qty,
                filled_price=_to_float(row.get("ft_ccld_unpr3")) or None,
                name=str(row.get("prdt_name", "")) or None,
                exchange=str(row.get("ovrs_excg_cd", normalized)),
                order_time=str(row.get("ord_tmd", "")) or None,
                raw_status=str(row.get("prcs_stat_name", "")) or None,
            ),
        )
    return orders


def _format_price(price: float) -> str:
    return f"{price:.4f}".rstrip("0").rstrip(".")


def buy(
    client: KisClient,
    ticker: str,
    *,
    exchange: str = "NASD",
    qty: int | None = None,
    price: float | None = None,
    amount: float | None = None,
) -> Order:
    normalized = normalize_exchange(exchange)
    if qty is None and amount is None:
        raise ValueError("either qty or amount is required")
    if qty is not None and amount is not None:
        raise ValueError("qty and amount cannot be used together")
    if price is None:
        price = get_price(client, ticker, normalized).current
    if amount is not None and qty is None:
        qty = floor(amount / price)
        if qty <= 0:
            raise ValueError(f"{amount:.2f} is not enough to buy one share of {ticker}")

    payload = client.post(
        "/uapi/overseas-stock/v1/trading/order",
        tr_id="TTTT1002U",
        body={
            **_account_body(client),
            "OVRS_EXCG_CD": normalized,
            "PDNO": ticker.upper(),
            "ORD_QTY": str(qty),
            "OVRS_ORD_UNPR": _format_price(price),
            "CTAC_TLNO": "",
            "MGCO_APTM_ODNO": "",
            "ORD_SVR_DVSN_CD": "0",
            "ORD_DVSN": "00",
        },
    )
    assert qty is not None
    output = payload["output"]
    return Order(
        order_id=str(output.get("ODNO", "")),
        symbol=ticker.upper(),
        market=Market.US,
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        qty=qty,
        price=price,
        status=OrderStatus.PENDING,
        filled_qty=0,
        filled_price=None,
        exchange=normalized,
        order_time=str(output.get("ORD_TMD", "")) or None,
    )


def sell(
    client: KisClient,
    ticker: str,
    *,
    exchange: str = "NASD",
    qty: int | None = None,
    price: float | None = None,
    sell_all: bool = False,
) -> Order:
    normalized = normalize_exchange(exchange)
    if sell_all:
        balance = get_balance(client)
        matches = [position for position in balance.positions if position.symbol == ticker.upper()]
        if not matches:
            raise ValueError(f"no position found for {ticker}")
        qty = matches[0].qty
    if qty is None or qty <= 0:
        raise ValueError("qty is required")
    if price is None:
        price = get_price(client, ticker, normalized).current

    payload = client.post(
        "/uapi/overseas-stock/v1/trading/order",
        tr_id="TTTT1006U",
        body={
            **_account_body(client),
            "OVRS_EXCG_CD": normalized,
            "PDNO": ticker.upper(),
            "ORD_QTY": str(qty),
            "OVRS_ORD_UNPR": _format_price(price),
            "CTAC_TLNO": "",
            "MGCO_APTM_ODNO": "",
            "SLL_TYPE": "00",
            "ORD_SVR_DVSN_CD": "0",
            "ORD_DVSN": "00",
        },
    )
    output = payload["output"]
    return Order(
        order_id=str(output.get("ODNO", "")),
        symbol=ticker.upper(),
        market=Market.US,
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        qty=qty,
        price=price,
        status=OrderStatus.PENDING,
        filled_qty=0,
        filled_price=None,
        exchange=normalized,
        order_time=str(output.get("ORD_TMD", "")) or None,
    )


def cancel(client: KisClient, order_id: str, ticker: str, exchange: str = "NASD") -> dict[str, str]:
    normalized = normalize_exchange(exchange)
    payload = client.post(
        "/uapi/overseas-stock/v1/trading/order-rvsecncl",
        tr_id="TTTT1004U",
        body={
            **_account_body(client),
            "OVRS_EXCG_CD": normalized,
            "PDNO": ticker.upper(),
            "ORGN_ODNO": order_id,
            "RVSE_CNCL_DVSN_CD": "02",
            "ORD_QTY": "0",
            "OVRS_ORD_UNPR": "0",
            "CTAC_TLNO": "",
            "MGCO_APTM_ODNO": "",
            "ORD_SVR_DVSN_CD": "0",
        },
    )
    output = payload["output"]
    return {
        "status": "cancelled",
        "ticker": ticker.upper(),
        "exchange": normalized,
        "order_id": str(output.get("ODNO", order_id)),
        "order_time": str(output.get("ORD_TMD", "")),
    }
