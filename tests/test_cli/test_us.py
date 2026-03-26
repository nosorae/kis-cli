"""US CLI tests."""

from __future__ import annotations

import json
from contextlib import nullcontext

from kis_cli.api.types import Market, Price, RankingItem
from kis_cli.cli.main import cli


def test_us_price_json_output(runner, monkeypatch) -> None:
    monkeypatch.setattr("kis_cli.cli.us.build_client", lambda: nullcontext(object()))
    monkeypatch.setattr(
        "kis_cli.cli.us.us_stock.get_price",
        lambda client, ticker, exchange="NASD": Price(
            symbol=ticker,
            name=ticker,
            market=Market.US,
            current=182.35,
            change=2.15,
            change_pct=1.19,
            volume=45234567,
            open=180.5,
            high=183.2,
            low=179.8,
            currency="USD",
            exchange=exchange,
        ),
    )

    result = runner.invoke(cli, ["us", "price", "AAPL", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["exchange"] == "NASD"


def test_us_ranking_volume_json(runner, monkeypatch) -> None:
    monkeypatch.setattr("kis_cli.cli.us.build_client", lambda: nullcontext(object()))
    monkeypatch.setattr(
        "kis_cli.cli.us.us_stock.get_volume_ranking",
        lambda client, exchange="NASD", count=20: [
            RankingItem(
                rank=1,
                symbol="NVDA",
                name="NVIDIA Corp",
                market=Market.US,
                current=950.50,
                change=25.30,
                change_pct=2.73,
                volume=98765432,
                currency="USD",
                exchange="NASD",
            ),
        ],
    )

    result = runner.invoke(cli, ["us", "ranking", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert isinstance(payload, list)
    assert payload[0]["symbol"] == "NVDA"
    assert payload[0]["exchange"] == "NASD"


def test_us_ranking_change_json(runner, monkeypatch) -> None:
    monkeypatch.setattr("kis_cli.cli.us.build_client", lambda: nullcontext(object()))
    monkeypatch.setattr(
        "kis_cli.cli.us.us_stock.get_updown_ranking",
        lambda client, exchange="NASD", count=20, direction="up": [
            RankingItem(
                rank=1,
                symbol="AAPL",
                name="Apple Inc",
                market=Market.US,
                current=195.0,
                change=10.0,
                change_pct=5.41,
                volume=55000000,
                currency="USD",
                exchange="NASD",
            ),
        ],
    )

    result = runner.invoke(cli, ["us", "ranking", "--type", "change", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload[0]["change_pct"] == 5.41
