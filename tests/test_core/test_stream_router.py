"""Stream router tests."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from kis_cli.core.stream_router import (
    KR_ORDERBOOK_COLUMNS,
    KR_TRADE_COLUMNS,
    US_TRADE_COLUMNS,
    parse_data_message,
    parse_system_message,
)

if TYPE_CHECKING:
    import pytest


def test_parse_system_message_updates_state() -> None:
    state: dict[str, dict[str, str]] = {}
    raw = json.dumps(
        {
            "header": {"tr_id": "H0STCNI0", "tr_key": "test", "encrypt": "Y"},
            "body": {"rt_cd": "0", "msg1": "SUBSCRIBE OK", "output": {"key": "abc", "iv": "def"}},
        },
    )

    events, is_ping = parse_system_message(raw, state)

    assert is_ping is False
    assert events[0].parsed["message"] == "SUBSCRIBE OK"
    assert state["H0STCNI0"]["key"] == "abc"
    assert "key" not in events[0].parsed
    assert "iv" not in events[0].parsed


def test_parse_trade_message() -> None:
    state: dict[str, dict[str, str]] = {}
    payload = "^".join(
        [
            "005930",
            "093000",
            "71200",
            "2",
            "1200",
            "1.72",
            "71050",
            "70500",
            "71500",
            "70200",
            "71250",
            "71150",
            "100",
            "12345678",
            "1000000",
            "0",
            "0",
            "0",
            "0",
            "0",
            "0",
            "0",
            "0",
            "0",
            "090000",
            "0",
            "0",
            "091000",
            "0",
            "0",
            "092000",
            "0",
            "0",
            "20260325",
            "0",
            "N",
            "1000",
            "900",
            "5000",
            "4000",
            "0.1",
            "0",
            "0.0",
            "0",
            "0",
            "0",
        ],
    )

    assert len(payload.split("^")) == len(KR_TRADE_COLUMNS)

    events = parse_data_message(f"0|H0STCNT0|1|{payload}", state)

    assert len(events) == 1
    assert events[0].parsed["symbol"] == "005930"
    assert events[0].parsed["price"] == 71200.0


def test_parse_orderbook_message() -> None:
    state: dict[str, dict[str, str]] = {}
    payload = "^".join(
        ["005930", "093000", "0"]
        + [str(71200 + index * 10) for index in range(10)]
        + [str(71100 - index * 10) for index in range(10)]
        + [str(1000 + index) for index in range(10)]
        + [str(2000 + index) for index in range(10)]
        + ["15000", "25000", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
    )

    assert len(payload.split("^")) == len(KR_ORDERBOOK_COLUMNS)

    events = parse_data_message(f"0|H0STASP0|1|{payload}", state)

    assert len(events) == 1
    assert events[0].parsed["ask1"] == 71200.0
    assert events[0].parsed["bid_volume_total"] == 25000


def test_parse_encrypted_domestic_fill_message(monkeypatch: pytest.MonkeyPatch) -> None:
    state = {"H0STCNI0": {"encrypt": "Y", "key": "abc", "iv": "def"}}
    payload = "^".join(
        [
            "cust",
            "12345678",
            "202603250001",
            "",
            "02",
            "",
            "",
            "",
            "005930",
            "1",
            "71200",
            "093001",
            "N",
            "2",
            "Y",
            "0001",
            "1",
            "tester",
            "0",
            "",
            "",
            "",
            "",
            "",
            "삼성전자",
            "71200",
        ]
    )
    monkeypatch.setattr("kis_cli.core.stream_router._decrypt_payload", lambda *_args: payload)

    events = parse_data_message("1|H0STCNI0|1|encrypted", state)

    assert len(events) == 1
    assert events[0].encrypted is True
    assert events[0].parsed["event_type"] == "fill"
    assert events[0].parsed["order_id"] == "202603250001"


def test_parse_us_trade_message() -> None:
    state: dict[str, dict[str, str]] = {}
    payload = "^".join(
        [
            "DNASAAPL",
            "0",
            "20260324",
            "20260324",
            "133000",
            "20260325",
            "023000",
            "250.10",
            "251.00",
            "249.90",
            "250.55",
            "2",
            "1.23",
            "0.49",
            "250.50",
            "250.60",
            "10",
            "12",
            "77",
            "10767229",
            "100000",
            "1",
            "1",
            "1",
            "1",
        ]
    )

    assert len(payload.split("^")) == len(US_TRADE_COLUMNS)

    events = parse_data_message(f"0|HDFSCNT0|1|{payload}", state)

    assert len(events) == 1
    assert events[0].parsed["symbol"] == "AAPL"
    assert events[0].parsed["exchange"] == "NAS"
    assert events[0].parsed["price"] == 250.55
