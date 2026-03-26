"""Domestic trading commands."""

from __future__ import annotations

import click

from kis_cli.api import kr_stock
from kis_cli.cli._shared import build_client, ensure_confirmed, resolve_format
from kis_cli.output.formatter import emit
from kis_cli.output.tables import (
    render_balance,
    render_bars,
    render_orderbook,
    render_orders,
    render_price,
    render_ranking,
)


@click.group()
def kr() -> None:
    """Domestic stock commands."""


@kr.command()
@click.option("--type", "rank_type", type=click.Choice(["volume", "change"]), default="volume", show_default=True)
@click.option("--count", type=int, default=20, show_default=True)
@click.option("--direction", type=click.Choice(["up", "down"]), default="up", show_default=True)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def ranking(
    ctx: click.Context,
    rank_type: str,
    count: int,
    direction: str,
    format_override: str | None,
) -> None:
    """Fetch domestic stock ranking (volume or change rate)."""

    with build_client() as client:
        if rank_type == "volume":
            result = kr_stock.get_volume_ranking(client, count=count)
        else:
            result = kr_stock.get_fluctuation_ranking(client, count=count, direction=direction)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_ranking)


@kr.command()
@click.argument("symbol")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def price(ctx: click.Context, symbol: str, format_override: str | None) -> None:
    """Fetch the current domestic stock price."""

    with build_client() as client:
        result = kr_stock.get_price(client, symbol)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_price)


@kr.command()
@click.argument("symbol")
@click.option("--interval", type=int, default=1, show_default=True)
@click.option("--count", type=int, default=30, show_default=True)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def bars(
    ctx: click.Context, symbol: str, interval: int, count: int, format_override: str | None
) -> None:
    """Fetch domestic intraday bars."""

    with build_client() as client:
        result = kr_stock.get_bars(client, symbol, interval=interval, count=count)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_bars)


@kr.command()
@click.argument("symbol")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def orderbook(ctx: click.Context, symbol: str, format_override: str | None) -> None:
    """Fetch the domestic orderbook snapshot."""

    with build_client() as client:
        result = kr_stock.get_orderbook(client, symbol)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_orderbook)


@kr.command()
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def balance(ctx: click.Context, format_override: str | None) -> None:
    """Show domestic holdings and cash."""

    with build_client() as client:
        result = kr_stock.get_balance(client)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_balance)


@kr.command()
@click.option("--pending", is_flag=True, help="show only pending orders")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def orders(ctx: click.Context, pending: bool, format_override: str | None) -> None:
    """Show domestic order history."""

    with build_client() as client:
        result = kr_stock.get_orders(client, pending_only=pending)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_orders)


@kr.command()
@click.argument("symbol")
@click.option("--qty", type=int)
@click.option("--price", type=int)
@click.option("--amount", type=int)
@click.option("--confirm", "force", is_flag=True, help="skip the interactive confirmation prompt")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def buy(
    ctx: click.Context,
    symbol: str,
    qty: int | None,
    price: int | None,
    amount: int | None,
    force: bool,
    format_override: str | None,
) -> None:
    """Place a domestic buy order."""

    if qty is None and amount is None:
        raise click.ClickException("use --qty or --amount")
    if qty is not None and amount is not None:
        raise click.ClickException("--qty and --amount are mutually exclusive")

    ensure_confirmed(force, f"Place a domestic buy order for {symbol}?")
    with build_client() as client:
        result = kr_stock.buy(client, symbol, qty=qty, price=price, amount=amount)
    emit(
        result,
        fmt=resolve_format(ctx, format_override),
        render_text=lambda order: render_orders([order]),
    )


@kr.command()
@click.argument("symbol")
@click.option("--qty", type=int)
@click.option("--price", type=int)
@click.option("--all", "sell_all", is_flag=True)
@click.option("--confirm", "force", is_flag=True, help="skip the interactive confirmation prompt")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def sell(
    ctx: click.Context,
    symbol: str,
    qty: int | None,
    price: int | None,
    sell_all: bool,
    force: bool,
    format_override: str | None,
) -> None:
    """Place a domestic sell order."""

    if qty is None and not sell_all:
        raise click.ClickException("use --qty or --all")
    ensure_confirmed(force, f"Place a domestic sell order for {symbol}?")
    with build_client() as client:
        result = kr_stock.sell(client, symbol, qty=qty, price=price, sell_all=sell_all)
    emit(
        result,
        fmt=resolve_format(ctx, format_override),
        render_text=lambda order: render_orders([order]),
    )


@kr.command()
@click.argument("order_id")
@click.argument("symbol")
@click.option("--confirm", "force", is_flag=True, help="skip the interactive confirmation prompt")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def cancel(
    ctx: click.Context,
    order_id: str,
    symbol: str,
    force: bool,
    format_override: str | None,
) -> None:
    """Cancel a domestic order."""

    ensure_confirmed(force, f"Cancel domestic order {order_id} for {symbol}?")
    try:
        with build_client() as client:
            result = kr_stock.cancel(client, order_id, symbol)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    def render_text(data: dict[str, str]) -> None:
        click.echo(f"Cancelled {data['order_id']} for {data['symbol']}")

    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_text)
