"""Stream CLI tests."""

from __future__ import annotations

import json
from datetime import datetime

from kis_cli.api.types import Market, StreamChannel, StreamEvent
from kis_cli.cli.main import cli
from kis_cli.config import KisConfig
from kis_cli.core.market_time import KST


def test_stream_status_json(runner, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "kis_cli.cli.stream.load_config",
        lambda: KisConfig(
            app_key="test",
            app_secret="test",
            account_number="12345678",
            account_product_code="01",
            data_dir=tmp_path / "data",
        ),
    )

    class _FakeClient:
        def __init__(self, _config) -> None:
            pass

        def status(self) -> dict[str, object]:
            return {
                "ws_url": "ws://example.test",
                "approval_key_ready": True,
                "hts_id_configured": False,
            }

        def smoke(self) -> dict[str, object]:
            return self.status() | {"connected": True}

    monkeypatch.setattr("kis_cli.cli.stream.KisWebSocketClient", _FakeClient)

    result = runner.invoke(cli, ["stream", "status", "--connect", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["connected"] is True


def test_stream_us_trade_json_output(runner, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "kis_cli.cli.stream.load_config",
        lambda: KisConfig(
            app_key="test",
            app_secret="test",
            account_number="12345678",
            account_product_code="01",
            data_dir=tmp_path / "data",
        ),
    )

    class _FakeClient:
        def __init__(self, _config) -> None:
            pass

        def run(self, subscriptions, *, on_event, max_events, timeout, include_system) -> None:
            assert subscriptions[0].channel == StreamChannel.US_TRADE
            assert max_events == 2
            assert timeout == 3.0
            assert include_system is False
            on_event(
                StreamEvent(
                    channel=StreamChannel.US_TRADE,
                    market=Market.US,
                    key="DNASAAPL",
                    received_at=datetime.now(KST),
                    fields={},
                    parsed={"symbol": "AAPL", "exchange": "NAS", "price": 250.5},
                )
            )

    monkeypatch.setattr("kis_cli.cli.stream.KisWebSocketClient", _FakeClient)

    result = runner.invoke(
        cli,
        ["stream", "us", "trade", "AAPL", "--events", "2", "--timeout", "3", "--format", "json"],
    )

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["symbol"] == "AAPL"
    assert payload["channel"] == "us_trade"
