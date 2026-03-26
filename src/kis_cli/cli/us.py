"""US trading commands."""

from __future__ import annotations

import click

from kis_cli.api import us_stock
from kis_cli.cli._shared import build_client, ensure_confirmed, resolve_format
from kis_cli.output.formatter import emit
from kis_cli.output.tables import render_balance, render_bars, render_orders, render_price, render_ranking


@click.group()
def us() -> None:
    """US stock commands."""


@us.command()
@click.option("--type", "rank_type", type=click.Choice(["volume", "change"]), default="volume", show_default=True)
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--count", type=int, default=20, show_default=True)
@click.option("--direction", type=click.Choice(["up", "down"]), default="up", show_default=True)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def ranking(
    ctx: click.Context,
    rank_type: str,
    exchange: str,
    count: int,
    direction: str,
    format_override: str | None,
) -> None:
    """Fetch overseas stock ranking (volume or change rate)."""

    with build_client() as client:
        if rank_type == "volume":
            result = us_stock.get_volume_ranking(client, exchange=exchange, count=count)
        else:
            result = us_stock.get_updown_ranking(
                client, exchange=exchange, count=count, direction=direction
            )
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_ranking)


@us.command()
@click.argument("ticker")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def price(ctx: click.Context, ticker: str, exchange: str, format_override: str | None) -> None:
    """Fetch the current overseas stock price."""

    with build_client() as client:
        result = us_stock.get_price(client, ticker, exchange=exchange)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_price)


@us.command()
@click.argument("ticker")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--interval", type=int, default=1, show_default=True)
@click.option("--count", type=int, default=30, show_default=True)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def bars(
    ctx: click.Context,
    ticker: str,
    exchange: str,
    interval: int,
    count: int,
    format_override: str | None,
) -> None:
    """Fetch overseas intraday bars."""

    with build_client() as client:
        result = us_stock.get_bars(
            client, ticker, exchange=exchange, interval=interval, count=count
        )
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_bars)


@us.command()
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def balance(ctx: click.Context, format_override: str | None) -> None:
    """Show overseas holdings."""

    with build_client() as client:
        result = us_stock.get_balance(client)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_balance)


@us.command()
@click.option("--pending", is_flag=True, help="show only pending orders")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def orders(
    ctx: click.Context,
    pending: bool,
    exchange: str,
    format_override: str | None,
) -> None:
    """Show overseas orders."""

    with build_client() as client:
        result = us_stock.get_orders(client, pending_only=pending, exchange=exchange)
    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_orders)


@us.command()
@click.argument("ticker")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--qty", type=int)
@click.option("--price", type=float)
@click.option("--amount", type=float)
@click.option("--confirm", "force", is_flag=True, help="skip the interactive confirmation prompt")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def buy(
    ctx: click.Context,
    ticker: str,
    exchange: str,
    qty: int | None,
    price: float | None,
    amount: float | None,
    force: bool,
    format_override: str | None,
) -> None:
    """Place an overseas buy order."""

    if qty is None and amount is None:
        raise click.ClickException("use --qty or --amount")
    if qty is not None and amount is not None:
        raise click.ClickException("--qty and --amount are mutually exclusive")
    ensure_confirmed(force, f"Place an overseas buy order for {ticker} on {exchange}?")
    with build_client() as client:
        result = us_stock.buy(
            client, ticker, exchange=exchange, qty=qty, price=price, amount=amount
        )
    emit(
        result,
        fmt=resolve_format(ctx, format_override),
        render_text=lambda order: render_orders([order]),
    )


@us.command()
@click.argument("ticker")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--qty", type=int)
@click.option("--price", type=float)
@click.option("--all", "sell_all", is_flag=True)
@click.option("--confirm", "force", is_flag=True, help="skip the interactive confirmation prompt")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def sell(
    ctx: click.Context,
    ticker: str,
    exchange: str,
    qty: int | None,
    price: float | None,
    sell_all: bool,
    force: bool,
    format_override: str | None,
) -> None:
    """Place an overseas sell order."""

    if qty is None and not sell_all:
        raise click.ClickException("use --qty or --all")
    ensure_confirmed(force, f"Place an overseas sell order for {ticker} on {exchange}?")
    with build_client() as client:
        result = us_stock.sell(
            client, ticker, exchange=exchange, qty=qty, price=price, sell_all=sell_all
        )
    emit(
        result,
        fmt=resolve_format(ctx, format_override),
        render_text=lambda order: render_orders([order]),
    )


@us.command()
@click.argument("order_id")
@click.argument("ticker")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--confirm", "force", is_flag=True, help="skip the interactive confirmation prompt")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def cancel(
    ctx: click.Context,
    order_id: str,
    ticker: str,
    exchange: str,
    force: bool,
    format_override: str | None,
) -> None:
    """Cancel an overseas order."""

    ensure_confirmed(force, f"Cancel overseas order {order_id} for {ticker} on {exchange}?")
    with build_client() as client:
        result = us_stock.cancel(client, order_id, ticker, exchange=exchange)

    def render_text(data: dict[str, str]) -> None:
        click.echo(f"Cancelled {data['order_id']} for {data['ticker']} on {data['exchange']}")

    emit(result, fmt=resolve_format(ctx, format_override), render_text=render_text)
