"""`kis auth` command."""

from __future__ import annotations

import click
import httpx

from kis_cli.api.auth import TokenManager
from kis_cli.cli._shared import ctx_format
from kis_cli.config import ConfigurationError, load_config
from kis_cli.output.formatter import emit
from kis_cli.output.tables import render_token_status


@click.command()
@click.option(
    "--status", "status_only", is_flag=True, help="show token status without issuing a new token"
)
@click.option("--refresh", is_flag=True, help="force-refresh the cached token")
@click.option("--format", "format_override", type=click.Choice(["text", "json"]))
@click.pass_context
def auth(
    ctx: click.Context,
    status_only: bool,
    refresh: bool,
    format_override: str | None,
) -> None:
    """Issue or inspect the live KIS access token."""

    try:
        config = load_config()
    except ConfigurationError as exc:
        raise click.ClickException(str(exc)) from exc

    manager = TokenManager(config)
    fmt = format_override or ctx_format(ctx)

    if refresh:
        # Backup cache before clearing so we can restore on failure
        old_cache = manager.token_cache_path.read_bytes() if manager.token_cache_path.exists() else None
        manager.clear_token()
        try:
            manager.get_token(refresh=True)
        except httpx.HTTPStatusError as exc:
            # Restore the old cache so other commands keep working
            if old_cache is not None:
                manager.token_cache_path.write_bytes(old_cache)
            if exc.response.status_code == 403:
                raise click.ClickException(
                    "KIS API rejected token re-issue (403). "
                    "A valid token was already issued today — try again after it expires. "
                    "Existing cached token has been preserved."
                ) from exc
            raise
        emit(manager.get_token_status(), fmt=fmt, render_text=render_token_status)
        return

    if status_only:
        emit(manager.get_token_status(), fmt=fmt, render_text=render_token_status)
        return

    manager.get_token()
    emit(manager.get_token_status(), fmt=fmt, render_text=render_token_status)
