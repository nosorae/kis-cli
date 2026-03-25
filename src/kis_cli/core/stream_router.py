"""Raw frame parsing and normalized stream routing."""

from __future__ import annotations

import json
from datetime import datetime

from kis_cli.api.types import Market, StreamChannel, StreamEvent
from kis_cli.core.market_time import KST

KR_TRADE_COLUMNS = [
    "MKSC_SHRN_ISCD",
    "STCK_CNTG_HOUR",
    "STCK_PRPR",
    "PRDY_VRSS_SIGN",
    "PRDY_VRSS",
    "PRDY_CTRT",
    "WGHN_AVRG_STCK_PRC",
    "STCK_OPRC",
    "STCK_HGPR",
    "STCK_LWPR",
    "ASKP1",
    "BIDP1",
    "CNTG_VOL",
    "ACML_VOL",
    "ACML_TR_PBMN",
    "SELN_CNTG_CSNU",
    "SHNU_CNTG_CSNU",
    "NTBY_CNTG_CSNU",
    "CTTR",
    "SELN_CNTG_SMTN",
    "SHNU_CNTG_SMTN",
    "CCLD_DVSN",
    "SHNU_RATE",
    "PRDY_VOL_VRSS_ACML_VOL_RATE",
    "OPRC_HOUR",
    "OPRC_VRSS_PRPR_SIGN",
    "OPRC_VRSS_PRPR",
    "HGPR_HOUR",
    "HGPR_VRSS_PRPR_SIGN",
    "HGPR_VRSS_PRPR",
    "LWPR_HOUR",
    "LWPR_VRSS_PRPR_SIGN",
    "LWPR_VRSS_PRPR",
    "BSOP_DATE",
    "NEW_MKOP_CLS_CODE",
    "TRHT_YN",
    "ASKP_RSQN1",
    "BIDP_RSQN1",
    "TOTAL_ASKP_RSQN",
    "TOTAL_BIDP_RSQN",
    "VOL_TNRT",
    "PRDY_SMNS_HOUR_ACML_VOL",
    "PRDY_SMNS_HOUR_ACML_VOL_RATE",
    "HOUR_CLS_CODE",
    "MRKT_TRTM_CLS_CODE",
    "VI_STND_PRC",
]

KR_ORDERBOOK_COLUMNS = [
    "MKSC_SHRN_ISCD",
    "BSOP_HOUR",
    "HOUR_CLS_CODE",
    "ASKP1",
    "ASKP2",
    "ASKP3",
    "ASKP4",
    "ASKP5",
    "ASKP6",
    "ASKP7",
    "ASKP8",
    "ASKP9",
    "ASKP10",
    "BIDP1",
    "BIDP2",
    "BIDP3",
    "BIDP4",
    "BIDP5",
    "BIDP6",
    "BIDP7",
    "BIDP8",
    "BIDP9",
    "BIDP10",
    "ASKP_RSQN1",
    "ASKP_RSQN2",
    "ASKP_RSQN3",
    "ASKP_RSQN4",
    "ASKP_RSQN5",
    "ASKP_RSQN6",
    "ASKP_RSQN7",
    "ASKP_RSQN8",
    "ASKP_RSQN9",
    "ASKP_RSQN10",
    "BIDP_RSQN1",
    "BIDP_RSQN2",
    "BIDP_RSQN3",
    "BIDP_RSQN4",
    "BIDP_RSQN5",
    "BIDP_RSQN6",
    "BIDP_RSQN7",
    "BIDP_RSQN8",
    "BIDP_RSQN9",
    "BIDP_RSQN10",
    "TOTAL_ASKP_RSQN",
    "TOTAL_BIDP_RSQN",
    "OVTM_TOTAL_ASKP_RSQN",
    "OVTM_TOTAL_BIDP_RSQN",
    "ANTC_CNPR",
    "ANTC_CNQN",
    "ANTC_VOL",
    "ANTC_CNTG_VRSS",
    "ANTC_CNTG_VRSS_SIGN",
    "ANTC_CNTG_PRDY_CTRT",
    "ACML_VOL",
    "TOTAL_ASKP_RSQN_ICDC",
    "TOTAL_BIDP_RSQN_ICDC",
    "OVTM_TOTAL_ASKP_ICDC",
    "OVTM_TOTAL_BIDP_ICDC",
    "STCK_DEAL_CLS_CODE",
]

KR_FILLS_COLUMNS = [
    "CUST_ID",
    "ACNT_NO",
    "ODER_NO",
    "OODER_NO",
    "SELN_BYOV_CLS",
    "RCTF_CLS",
    "ODER_KIND",
    "ODER_COND",
    "STCK_SHRN_ISCD",
    "CNTG_QTY",
    "CNTG_UNPR",
    "STCK_CNTG_HOUR",
    "RFUS_YN",
    "CNTG_YN",
    "ACPT_YN",
    "BRNC_NO",
    "ODER_QTY",
    "ACNT_NAME",
    "ORD_COND_PRC",
    "ORD_EXG_GB",
    "POPUP_YN",
    "FILLER",
    "CRDT_CLS",
    "CRDT_LOAN_DATE",
    "CNTG_ISNM40",
    "ODER_PRC",
]

US_TRADE_COLUMNS = [
    "SYMB",
    "ZDIV",
    "TYMD",
    "XYMD",
    "XHMS",
    "KYMD",
    "KHMS",
    "OPEN",
    "HIGH",
    "LOW",
    "LAST",
    "SIGN",
    "DIFF",
    "RATE",
    "PBID",
    "PASK",
    "VBID",
    "VASK",
    "EVOL",
    "TVOL",
    "TAMT",
    "BIVL",
    "ASVL",
    "STRN",
    "MTYP",
]

US_FILLS_COLUMNS = [
    "CUST_ID",
    "ACNT_NO",
    "ODER_NO",
    "OODER_NO",
    "SELN_BYOV_CLS",
    "RCTF_CLS",
    "ODER_KIND2",
    "STCK_SHRN_ISCD",
    "CNTG_QTY",
    "CNTG_UNPR",
    "STCK_CNTG_HOUR",
    "RFUS_YN",
    "CNTG_YN",
    "ACPT_YN",
    "BRNC_NO",
    "ODER_QTY",
    "ACNT_NAME",
    "CNTG_ISNM",
    "ODER_COND",
    "DEBT_GB",
    "DEBT_DATE",
    "START_TM",
    "END_TM",
    "TM_DIV_TP",
    "CNTG_UNPR12",
]

TR_SPECS = {
    "H0STCNT0": (Market.KR, StreamChannel.KR_TRADE, KR_TRADE_COLUMNS),
    "H0STASP0": (Market.KR, StreamChannel.KR_ORDERBOOK, KR_ORDERBOOK_COLUMNS),
    "H0STCNI0": (Market.KR, StreamChannel.KR_FILLS, KR_FILLS_COLUMNS),
    "H0STCNI9": (Market.KR, StreamChannel.KR_FILLS, KR_FILLS_COLUMNS),
    "HDFSCNT0": (Market.US, StreamChannel.US_TRADE, US_TRADE_COLUMNS),
    "H0GSCNI0": (Market.US, StreamChannel.US_FILLS, US_FILLS_COLUMNS),
    "H0GSCNI9": (Market.US, StreamChannel.US_FILLS, US_FILLS_COLUMNS),
}


def _to_float(value: str) -> float:
    text = value.strip()
    if not text:
        return 0.0
    return float(text)


def _to_int(value: str) -> int:
    return int(_to_float(value))


def _decrypt_payload(payload: str, key: str, iv: str) -> str:
    try:
        from base64 import b64decode

        from Crypto.Cipher import AES
        from Crypto.Util.Padding import unpad
    except ModuleNotFoundError as exc:  # pragma: no cover - runtime dependency
        raise RuntimeError("pycryptodome is required to decode encrypted fills streams") from exc

    cipher = AES.new(key.encode("utf-8"), AES.MODE_CBC, iv.encode("utf-8"))
    return unpad(cipher.decrypt(b64decode(payload)), AES.block_size).decode("utf-8")


def parse_system_message(
    raw: str, state: dict[str, dict[str, str]]
) -> tuple[list[StreamEvent], bool]:
    payload = json.loads(raw)
    header = payload.get("header", {})
    body = payload.get("body")
    tr_id = str(header.get("tr_id", "SYSTEM"))
    tr_key = str(header.get("tr_key", ""))

    if tr_id != "PINGPONG":
        state[tr_id] = {
            "encrypt": str(header.get("encrypt", "")),
            "key": str(body.get("output", {}).get("key", "")) if isinstance(body, dict) else "",
            "iv": str(body.get("output", {}).get("iv", "")) if isinstance(body, dict) else "",
        }

    event = StreamEvent(
        channel=StreamChannel.SYSTEM,
        market=Market.KR if tr_id.startswith("H0ST") else Market.US,
        key=tr_key,
        received_at=datetime.now(KST),
        fields={},
        parsed={
            "tr_id": tr_id,
            "message": body.get("msg1") if isinstance(body, dict) else "PINGPONG",
            "ok": body.get("rt_cd") == "0" if isinstance(body, dict) else True,
        },
        encrypted=False,
    )
    return [event], tr_id == "PINGPONG"


def _normalize_event(tr_id: str, fields: dict[str, str]) -> dict[str, object]:
    if tr_id == "H0STCNT0":
        return {
            "symbol": fields["MKSC_SHRN_ISCD"],
            "price": _to_float(fields["STCK_PRPR"]),
            "change": _to_float(fields["PRDY_VRSS"]),
            "change_pct": _to_float(fields["PRDY_CTRT"]),
            "volume": _to_int(fields["CNTG_VOL"]),
            "ask1": _to_float(fields["ASKP1"]),
            "bid1": _to_float(fields["BIDP1"]),
        }
    if tr_id == "H0STASP0":
        return {
            "symbol": fields["MKSC_SHRN_ISCD"],
            "ask1": _to_float(fields["ASKP1"]),
            "bid1": _to_float(fields["BIDP1"]),
            "ask_volume_total": _to_int(fields["TOTAL_ASKP_RSQN"]),
            "bid_volume_total": _to_int(fields["TOTAL_BIDP_RSQN"]),
        }
    if tr_id in {"H0STCNI0", "H0STCNI9"}:
        event_type = "fill" if fields["CNTG_YN"] == "2" else "notice"
        return {
            "order_id": fields["ODER_NO"],
            "symbol": fields["STCK_SHRN_ISCD"],
            "qty": _to_int(fields["CNTG_QTY"]),
            "price": _to_float(fields["CNTG_UNPR"]),
            "event_type": event_type,
            "accepted": fields["ACPT_YN"],
            "rejected": fields["RFUS_YN"],
        }
    if tr_id == "HDFSCNT0":
        symbol = fields["SYMB"][4:] if len(fields["SYMB"]) > 4 else fields["SYMB"]
        exchange = fields["SYMB"][1:4] if len(fields["SYMB"]) > 4 else None
        return {
            "symbol": symbol,
            "exchange": exchange,
            "price": _to_float(fields["LAST"]),
            "change": _to_float(fields["DIFF"]),
            "change_pct": _to_float(fields["RATE"]),
            "volume": _to_int(fields["EVOL"]),
            "bid": _to_float(fields["PBID"]),
            "ask": _to_float(fields["PASK"]),
        }
    if tr_id in {"H0GSCNI0", "H0GSCNI9"}:
        return {
            "order_id": fields["ODER_NO"],
            "symbol": fields["STCK_SHRN_ISCD"],
            "qty": _to_int(fields["CNTG_QTY"]),
            "price": _to_float(fields["CNTG_UNPR"]),
            "event_type": "fill" if fields["CNTG_YN"] == "2" else "notice",
            "accepted": fields["ACPT_YN"],
            "rejected": fields["RFUS_YN"],
        }
    return dict(fields)


def parse_data_message(raw: str, state: dict[str, dict[str, str]]) -> list[StreamEvent]:
    frame_type, tr_id, row_count_text, payload = raw.split("|", 3)
    market, channel, columns = TR_SPECS[tr_id]

    meta = state.get(tr_id, {})
    encrypted = meta.get("encrypt") == "Y" or frame_type == "1"
    if encrypted:
        payload = _decrypt_payload(payload, meta.get("key", ""), meta.get("iv", ""))

    values = payload.split("^")
    row_count = max(1, int(row_count_text))
    row_size = len(columns)
    events: list[StreamEvent] = []
    for row_index in range(row_count):
        offset = row_index * row_size
        row_values = values[offset : offset + row_size]
        if len(row_values) != row_size:
            break
        fields = dict(zip(columns, row_values, strict=True))
        key = (
            fields.get("MKSC_SHRN_ISCD")
            or fields.get("SYMB")
            or fields.get("STCK_SHRN_ISCD")
            or fields.get("ODER_NO")
            or ""
        )
        events.append(
            StreamEvent(
                channel=channel,
                market=market,
                key=key,
                received_at=datetime.now(KST),
                fields=fields,
                parsed=_normalize_event(tr_id, fields),
                encrypted=encrypted,
            ),
        )
    return events
