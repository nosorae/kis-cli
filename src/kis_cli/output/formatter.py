"""Unified text and JSON output helpers."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

import click


def _to_jsonable(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return _to_jsonable(asdict(value))
    if isinstance(value, Mapping):
        return {key: _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, tuple):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    return value


def emit(data: Any, *, fmt: str, render_text: Callable[[Any], None]) -> None:
    """Emit human or JSON output."""

    if fmt == "json":
        click.echo(json.dumps(_to_jsonable(data), ensure_ascii=False))
        return
    render_text(data)


def fail(message: str, *, code: int = 1) -> None:
    """Raise a Click-friendly error."""

    raise click.ClickException(f"{message} (exit={code})" if code != 1 else message)
