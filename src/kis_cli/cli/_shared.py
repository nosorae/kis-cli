"""Shared CLI helpers."""

from __future__ import annotations

import click

from kis_cli.api.client import KisClient
from kis_cli.config import ConfigurationError, load_config


def ctx_format(ctx: click.Context) -> str:
    return str(ctx.obj.get("format", "text"))


def resolve_format(ctx: click.Context, override: str | None) -> str:
    return override or ctx_format(ctx)


def build_client() -> KisClient:
    try:
        return KisClient(load_config())
    except ConfigurationError as exc:
        raise click.ClickException(str(exc)) from exc


def ensure_confirmed(force: bool, message: str) -> None:
    if force:
        return
    if not click.confirm(message, default=False):
        raise click.Abort()


def require_hts_id() -> str:
    try:
        config = load_config()
    except ConfigurationError as exc:
        raise click.ClickException(str(exc)) from exc
    if config.hts_id is None:
        raise click.ClickException("KIS_HTS_ID is required for fills streams")
    return config.hts_id
