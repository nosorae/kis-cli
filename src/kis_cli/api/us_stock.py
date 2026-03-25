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
    if not text:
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


def _get_buying_power(client: KisClient, exchange: str = "NASD") -> float:
    """Fetch available cash via inquire-psamount (works during US market hours)."""
    try:
        payload = client.get(
            "/uapi/overseas-stock/v1/trading/inquire-psamount",
            tr_id="TTTS3007R",
            params={
                **_account_body(client),
                "OVRS_EXCG_CD": normalize_exchange(exchange),
                "OVRS_ORD_UNPR": "1.00",
                "ITEM_CD": "AAPL",
            },
        )
        output = payload.get("output", {})
        return _to_float(output.get("ord_psbl_frcr_amt"))
    except Exception:
        return 0.0


def _status_from_pending_row(qty: int, filled_qty: int, remaining_qty: int) -> OrderStatus:
    if remaining_qty <= 0 and filled_qty >= qty:
        return OrderStatus.FILLED
    if filled_qty <= 0:
        return OrderStatus.PENDING
    return OrderStatus.PARTIAL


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
    payload = client.get(
        "/uapi/overseas-stock/v1/trading/inquire-balance",
        tr_id="TTTS3012R",
        params={
            **_account_body(client),
            "OVRS_EXCG_CD": " ",
            "TR_CRCY_CD": " ",
            "CTX_AREA_FK200": "",
            "CTX_AREA_NK200": "",
        },
    )

    positions: list[Position] = []
    rows = payload.get("output1", [])
    if isinstance(rows, list):
        for row in rows:
            symbol = str(row.get("ovrs_pdno", "")).strip()
            qty = _to_int(row.get("ovrs_cblc_qty"))
            if not symbol or qty <= 0:
                continue
            exchange = str(row.get("ovrs_excg_cd", "")).strip() or None
            currency = str(row.get("tr_crcy_cd", "")).strip() or None
            positions.append(
                Position(
                    symbol=symbol,
                    name=str(row.get("ovrs_item_name", symbol)),
                    market=Market.US,
                    qty=qty,
                    avg_price=_to_float(row.get("pchs_avg_pric")),
                    current_price=_to_float(row.get("now_pric2")),
                    pnl=_to_float(row.get("frcr_evlu_pfls_amt")),
                    pnl_pct=_to_float(row.get("evlu_pfls_rt")),
                    market_value=_to_float(row.get("ovrs_stck_evlu_amt")),
                    currency=currency,
                    exchange=exchange,
                ),
            )

    summary = payload.get("output2", {})
    if not isinstance(summary, dict):
        summary = {}

    available_cash = _to_float(summary.get("frcr_pchs_amt1"))
    total_value = _to_float(summary.get("tot_evlu_pfls_amt"))

    # inquire-balance returns empty during US market hours.
    # Fall back to inquire-psamount to get available cash.
    if not positions and available_cash == 0.0:
        available_cash = _get_buying_power(client)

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
