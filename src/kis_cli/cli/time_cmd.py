"""`kis time` command."""

from __future__ import annotations

from datetime import datetime

import click

from kis_cli.cli._shared import ctx_format
from kis_cli.core.market_time import EST, KST, MarketTime, MarketWindow
from kis_cli.output.formatter import emit


@click.command("time")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def time_cmd(ctx: click.Context, format_override: str | None) -> None:
    """Show the current KR and US market phases."""

    market_time = MarketTime()
    now_kst = datetime.now(KST)
    now_est = datetime.now(EST)
    snapshot = {
        "kst": now_kst,
        "est": now_est,
        "kr_market": market_time.kr_status(now_kst),
        "us_market": market_time.us_status(now_est),
    }

    def render_text(data: dict[str, datetime | MarketWindow]) -> None:
        kst = data["kst"]
        est = data["est"]
        kr_market = data["kr_market"]
        us_market = data["us_market"]
        assert isinstance(kst, datetime)
        assert isinstance(est, datetime)
        assert isinstance(kr_market, MarketWindow)
        assert isinstance(us_market, MarketWindow)
        click.echo(
            f"KST: {kst.strftime('%Y-%m-%d %H:%M:%S %Z')}  [{kr_market.label}]",
        )
        click.echo(
            f"EST: {est.strftime('%Y-%m-%d %H:%M:%S %Z')}  [{us_market.label}]",
        )

    emit(snapshot, fmt=format_override or ctx_format(ctx), render_text=render_text)
