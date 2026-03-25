"""Market time helpers for resident-agent workflows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
EST = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class MarketWindow:
    """Market phase descriptor."""

    code: str
    label: str


class MarketTime:
    """Determine the current trading phase for KR and US markets."""

    def kr_status(self, current: datetime) -> MarketWindow:
        current_time = current.timetz().replace(tzinfo=None)
        if current.weekday() >= 5:
            return MarketWindow("closed", "주말 휴장")
        if time(8, 0) <= current_time < time(9, 0):
            return MarketWindow("pre-market", "장전 시간외")
        if time(9, 0) <= current_time < time(15, 30):
            return MarketWindow("regular", "정규장")
        if time(15, 30) <= current_time < time(18, 0):
            return MarketWindow("after-hours", "장후 시간외")
        return MarketWindow("closed", "폐장")

    def us_status(self, current: datetime) -> MarketWindow:
        current_time = current.timetz().replace(tzinfo=None)
        if current.weekday() >= 5:
            return MarketWindow("closed", "주말 휴장")
        if time(4, 0) <= current_time < time(9, 30):
            return MarketWindow("pre-market", "프리마켓")
        if time(9, 30) <= current_time < time(16, 0):
            return MarketWindow("regular", "정규장")
        if time(16, 0) <= current_time < time(20, 0):
            return MarketWindow("after-hours", "애프터마켓")
        return MarketWindow("closed", "폐장")
