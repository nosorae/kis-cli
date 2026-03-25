"""Top-level Click entrypoint for kis-cli."""

from __future__ import annotations

import click

from kis_cli.cli.auth import auth
from kis_cli.cli.kr import kr
from kis_cli.cli.stream import stream
from kis_cli.cli.time_cmd import time_cmd
from kis_cli.cli.us import us


@click.group()
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
    help="output format",
)
@click.pass_context
def cli(ctx: click.Context, output_format: str) -> None:
    """Live KIS CLI for resident agent sessions."""

    ctx.ensure_object(dict)
    ctx.obj["format"] = output_format


cli.add_command(auth)
cli.add_command(time_cmd)
cli.add_command(kr)
cli.add_command(us)
cli.add_command(stream)
