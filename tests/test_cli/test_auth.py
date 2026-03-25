"""Auth CLI tests."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from kis_cli.cli.main import cli
from kis_cli.core.market_time import KST


def test_auth_status_no_token(runner, monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("KIS_APP_KEY", "test")
    monkeypatch.setenv("KIS_APP_SECRET", "test")
    monkeypatch.setenv("KIS_ACCOUNT_NO", "12345678-01")

    result = runner.invoke(cli, ["auth", "--status", "--format", "json"])

    assert result.exit_code == 0
    assert result.output.strip() == "null"


def test_auth_status_valid_json(runner, monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("KIS_APP_KEY", "test")
    monkeypatch.setenv("KIS_APP_SECRET", "test")
    monkeypatch.setenv("KIS_ACCOUNT_NO", "12345678-01")
    cache_dir = tmp_path / "data"
    cache_dir.mkdir()
    expires_at = datetime.now(KST) + timedelta(hours=2)
    (cache_dir / ".token_cache.json").write_text(
        json.dumps({"access_token": "cached", "expires_at": expires_at.isoformat()}),
        encoding="utf-8",
    )

    result = runner.invoke(cli, ["auth", "--status", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["remaining_seconds"] > 0
