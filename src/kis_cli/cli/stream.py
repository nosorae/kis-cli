"""Realtime stream commands."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import click

from kis_cli.api.websocket import (
    KisWebSocketClient,
    Subscription,
    kr_fills_subscription,
    kr_orderbook_subscription,
    kr_trade_subscription,
    us_fills_subscription,
    us_trade_subscription,
)
from kis_cli.cli._shared import require_hts_id, resolve_format
from kis_cli.config import ConfigurationError, load_config
from kis_cli.output.tables import render_stream_event

if TYPE_CHECKING:
    from kis_cli.api.types import StreamEvent


@click.group()
def stream() -> None:
    """Realtime stream commands."""


@stream.command("status")
@click.option(
    "--connect",
    "do_connect",
    is_flag=True,
    help="open and immediately close a websocket connection",
)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def status(ctx: click.Context, do_connect: bool, format_override: str | None) -> None:
    """Show websocket readiness."""

    try:
        config = load_config()
    except ConfigurationError as exc:
        raise click.ClickException(str(exc)) from exc
    client = KisWebSocketClient(config)
    result = client.smoke() if do_connect else client.status()
    fmt = resolve_format(ctx, format_override)
    if fmt == "json":
        click.echo(json.dumps(result, ensure_ascii=False))
    else:
        for key, value in result.items():
            click.echo(f"{key}: {value}")


@stream.group()
def kr() -> None:
    """Domestic realtime streams."""


@stream.group()
def us() -> None:
    """US realtime streams."""


def _run_stream(
    *,
    subscriptions: list[Subscription],
    format_name: str,
    include_system: bool = False,
    events: int = 0,
    timeout: float | None = None,
) -> None:
    try:
        config = load_config()
    except ConfigurationError as exc:
        raise click.ClickException(str(exc)) from exc
    client = KisWebSocketClient(config)

    def on_event(event: StreamEvent) -> None:
        if format_name == "json":
            click.echo(
                json.dumps(
                    event.parsed | {"channel": event.channel.value, "key": event.key},
                    ensure_ascii=False,
                )
            )
        else:
            render_stream_event(event)

    client.run(
        subscriptions,
        on_event=on_event,
        max_events=events,
        timeout=timeout,
        include_system=include_system,
    )


@kr.command("trade")
@click.argument("symbol")
@click.option(
    "--events",
    type=int,
    default=0,
    show_default=True,
    help="stop after N events; 0 means keep streaming",
)
@click.option(
    "--timeout", type=float, default=None, help="stop after N seconds without a new frame"
)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def kr_trade(
    ctx: click.Context,
    symbol: str,
    events: int,
    timeout: float | None,
    format_override: str | None,
) -> None:
    """Stream domestic trade prints."""

    _run_stream(
        subscriptions=[kr_trade_subscription(symbol)],
        format_name=resolve_format(ctx, format_override),
        events=events,
        timeout=timeout,
    )


@kr.command("orderbook")
@click.argument("symbol")
@click.option("--events", type=int, default=0, show_default=True)
@click.option("--timeout", type=float, default=None)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def kr_orderbook(
    ctx: click.Context,
    symbol: str,
    events: int,
    timeout: float | None,
    format_override: str | None,
) -> None:
    """Stream domestic orderbook updates."""

    _run_stream(
        subscriptions=[kr_orderbook_subscription(symbol)],
        format_name=resolve_format(ctx, format_override),
        events=events,
        timeout=timeout,
    )


@kr.command("fills")
@click.option("--events", type=int, default=0, show_default=True)
@click.option("--timeout", type=float, default=None)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def kr_fills(
    ctx: click.Context,
    events: int,
    timeout: float | None,
    format_override: str | None,
) -> None:
    """Stream domestic order notices and fills."""

    _run_stream(
        subscriptions=[kr_fills_subscription(require_hts_id())],
        format_name=resolve_format(ctx, format_override),
        events=events,
        timeout=timeout,
    )


@us.command("trade")
@click.argument("ticker")
@click.option("--exchange", default="NASD", show_default=True)
@click.option("--events", type=int, default=0, show_default=True)
@click.option("--timeout", type=float, default=None)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def us_trade(
    ctx: click.Context,
    ticker: str,
    exchange: str,
    events: int,
    timeout: float | None,
    format_override: str | None,
) -> None:
    """Stream overseas trade prints."""

    _run_stream(
        subscriptions=[us_trade_subscription(ticker, exchange.upper())],
        format_name=resolve_format(ctx, format_override),
        events=events,
        timeout=timeout,
    )


@us.command("fills")
@click.option("--events", type=int, default=0, show_default=True)
@click.option("--timeout", type=float, default=None)
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def us_fills(
    ctx: click.Context,
    events: int,
    timeout: float | None,
    format_override: str | None,
) -> None:
    """Stream overseas order notices and fills."""

    _run_stream(
        subscriptions=[us_fills_subscription(require_hts_id())],
        format_name=resolve_format(ctx, format_override),
        events=events,
        timeout=timeout,
    )
