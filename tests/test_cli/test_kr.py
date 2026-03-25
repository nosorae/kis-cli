"""Domestic CLI tests."""

from __future__ import annotations

import json
from contextlib import nullcontext

from kis_cli.api.types import Market, Price
from kis_cli.cli.main import cli


def test_kr_price_json_output(runner, monkeypatch) -> None:
    monkeypatch.setattr("kis_cli.cli.kr.build_client", lambda: nullcontext(object()))
    monkeypatch.setattr(
        "kis_cli.cli.kr.kr_stock.get_price",
        lambda client, symbol: Price(
            symbol=symbol,
            name="삼성전자",
            market=Market.KR,
            current=71200,
            change=1200,
            change_pct=1.72,
            volume=12345678,
            open=70500,
            high=71500,
            low=70200,
            currency="KRW",
        ),
    )

    result = runner.invoke(cli, ["kr", "price", "005930", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["current"] == 71200
