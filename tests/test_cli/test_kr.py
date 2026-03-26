"""Domestic CLI tests."""

from __future__ import annotations

import json
from contextlib import nullcontext

from kis_cli.api.types import Market, Price, RankingItem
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


def test_kr_ranking_volume_json(runner, monkeypatch) -> None:
    monkeypatch.setattr("kis_cli.cli.kr.build_client", lambda: nullcontext(object()))
    monkeypatch.setattr(
        "kis_cli.cli.kr.kr_stock.get_volume_ranking",
        lambda client, count=20: [
            RankingItem(
                rank=1,
                symbol="005930",
                name="삼성전자",
                market=Market.KR,
                current=71200,
                change=1200,
                change_pct=1.72,
                volume=12345678,
                currency="KRW",
            ),
        ],
    )

    result = runner.invoke(cli, ["kr", "ranking", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert isinstance(payload, list)
    assert payload[0]["symbol"] == "005930"
    assert payload[0]["rank"] == 1


def test_kr_ranking_change_json(runner, monkeypatch) -> None:
    monkeypatch.setattr("kis_cli.cli.kr.build_client", lambda: nullcontext(object()))
    monkeypatch.setattr(
        "kis_cli.cli.kr.kr_stock.get_fluctuation_ranking",
        lambda client, count=20, direction="up": [
            RankingItem(
                rank=1,
                symbol="000660",
                name="SK하이닉스",
                market=Market.KR,
                current=185000,
                change=15000,
                change_pct=8.82,
                volume=5678901,
                currency="KRW",
            ),
        ],
    )

    result = runner.invoke(cli, ["kr", "ranking", "--type", "change", "--format", "json"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload[0]["change_pct"] == 8.82
