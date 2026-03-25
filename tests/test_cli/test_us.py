"""US CLI tests."""

from __future__ import annotations

import json
from contextlib import nullcontext

from kis_cli.api.types import Market, Price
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
