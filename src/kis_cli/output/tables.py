"""Human-readable renderers for structured KIS data."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from kis_cli.api.auth import CredentialStatus
    from kis_cli.api.types import Balance, Bar, Order, OrderBook, Price, RankingItem, StreamEvent


def _signed(value: float, precision: int = 2) -> str:
    sign = "+" if value > 0 else ""
    return f"{sign}{value:,.{precision}f}"


def render_token_status(status: CredentialStatus | None) -> None:
    if status is None:
        click.echo("No token cached.")
        return
    click.echo("Token Status: valid" if status.remaining_seconds > 0 else "Token Status: expired")
    if status.issued_at is not None:
        click.echo(f"Issued:   {status.issued_at.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    click.echo(f"Expires:  {status.expires_at.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    remaining = max(0, status.remaining_seconds)
    click.echo(f"Remaining: {remaining // 3600}h {(remaining % 3600) // 60}m")


def render_price(price: Price) -> None:
    currency = price.currency or ("KRW" if price.market.value == "kr" else "USD")
    prefix = "$" if currency == "USD" else ""
    click.echo(f"Symbol:   {price.symbol} ({price.name})")
    if price.exchange:
        click.echo(f"Exchange: {price.exchange}")
    click.echo(
        f"Price:    {prefix}{price.current:,.2f}"
        if currency != "KRW"
        else f"Price:    {price.current:,.0f} KRW"
    )
    click.echo(f"Change:   {_signed(price.change)} ({_signed(price.change_pct)}%)")
    click.echo(f"Volume:   {price.volume:,}")
    if currency == "KRW":
        click.echo(f"Open:     {price.open:,.0f} / High: {price.high:,.0f} / Low: {price.low:,.0f}")
    else:
        click.echo(
            f"Open:     {prefix}{price.open:,.2f} / High: {prefix}{price.high:,.2f}"
            f" / Low: {prefix}{price.low:,.2f}"
        )


def render_bars(bars: list[Bar]) -> None:
    if not bars:
        click.echo("No bars returned.")
        return
    click.echo(
        f"{'Timestamp':<25} {'Open':>12} {'High':>12} {'Low':>12} {'Close':>12} {'Volume':>12}"
    )
    for bar in bars:
        click.echo(
            f"{bar.timestamp.isoformat():<25} {bar.open:>12,.2f} {bar.high:>12,.2f} "
            f"{bar.low:>12,.2f} {bar.close:>12,.2f} {bar.volume:>12,}",
        )


def render_orderbook(orderbook: OrderBook) -> None:
    click.echo(f"Orderbook: {orderbook.symbol}")
    click.echo(f"{'Ask':>12} {'AskVol':>12} | {'Bid':>12} {'BidVol':>12}")
    for ask, bid in zip(orderbook.asks, orderbook.bids, strict=False):
        click.echo(
            f"{ask.price:>12,.2f} {ask.volume:>12,} | {bid.price:>12,.2f} {bid.volume:>12,}",
        )
    click.echo(
        f"Totals: ask {orderbook.total_ask_volume:,} / bid {orderbook.total_bid_volume:,}",
    )


def render_balance(balance: Balance) -> None:
    currency = balance.currency or ("KRW" if balance.market.value == "kr" else "USD")
    prefix = "$" if currency == "USD" else ""
    if not balance.positions:
        click.echo("No positions.")
    else:
        click.echo(
            f"{'Symbol':<10} {'Name':<20} {'Qty':>8} {'Avg':>12}"
            f" {'Current':>12} {'PnL':>14} {'PnL%':>10}",
        )
        for position in balance.positions:
            click.echo(
                f"{position.symbol:<10} {position.name[:20]:<20} {position.qty:>8,} "
                f"{position.avg_price:>12,.2f} {position.current_price:>12,.2f} "
                f"{position.pnl:>14,.2f} {position.pnl_pct:>10,.2f}",
            )
    click.echo("")
    click.echo(f"Available Cash: {prefix}{balance.available_cash:,.2f}")
    click.echo(f"Total Value:    {prefix}{balance.total_value:,.2f}")
    if balance.net_asset is not None:
        click.echo(f"Net Asset:      {prefix}{balance.net_asset:,.2f}")


def render_orders(orders: list[Order]) -> None:
    if not orders:
        click.echo("No orders.")
        return
    click.echo(
        f"{'OrderID':<12} {'Symbol':<10} {'Side':<5} {'Type':<8}"
        f" {'Qty':>8} {'Price':>12} {'Filled':>8} {'Status':<10}",
    )
    for order in orders:
        price_text = "market" if order.price is None else f"{order.price:,.2f}"
        click.echo(
            f"{order.order_id:<12} {order.symbol:<10} "
            f"{order.side.value:<5} {order.order_type.value:<8} "
            f"{order.qty:>8,} {price_text:>12} "
            f"{order.filled_qty:>8,} {order.status.value:<10}",
        )


def render_ranking(items: list[RankingItem]) -> None:
    if not items:
        click.echo("No ranking data.")
        return
    is_kr = items[0].market.value == "kr"
    click.echo(
        f"{'#':>3} {'Symbol':<10} {'Name':<20} {'Price':>12}"
        f" {'Change':>10} {'Chg%':>8} {'Volume':>14}"
    )
    for item in items:
        prefix = "" if is_kr else "$"
        price_fmt = f"{item.current:,.0f}" if is_kr else f"{prefix}{item.current:,.2f}"
        chg_fmt = f"{_signed(item.change, 0 if is_kr else 2)}"
        click.echo(
            f"{item.rank:>3} {item.symbol:<10} {item.name[:20]:<20} {price_fmt:>12}"
            f" {chg_fmt:>10} {_signed(item.change_pct):>7}% {item.volume:>14,}"
        )


def render_stream_event(event: StreamEvent) -> None:
    click.echo(
        f"{event.received_at.isoformat()} {event.channel.value} {event.key} "
        f"{json.dumps(event.parsed, ensure_ascii=False, default=str)}",
    )


