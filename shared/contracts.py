from enum import Enum
from typing import TypedDict


class FocusStatus(str, Enum):
    """組員 B（AI 視覺）統一回傳的狀態常數"""
    FOCUSED = "FOCUSED"   # 專注中
    PHONE = "PHONE"       # 滑手機
    SLEEP = "SLEEP"       # 打瞌睡 / 低頭過久
    AWAY = "AWAY"         # 離席


class PomodoroState(str, Enum):
    """組員 A（硬體核心）的蕃茄鐘狀態機"""
    IDLE = "IDLE"         # 待機中
    FOCUSING = "FOCUSING" # 專注倒數中
    PAUSED = "PAUSED"     # 離席或手動暫停
    BREAK = "BREAK"       # 休息倒數中


class DistractionEvent(TypedDict):
    """組員 A 呼叫組員 C（資料庫）寫入分心紀錄時的標準格式"""
    session_id: int
    event_type: str       # FocusStatus.PHONE.value 或 FocusStatus.SLEEP.value
    timestamp: str        # ISO 8601 格式，例如 "2026-12-01T14:30:00"
    duration_sec: int     # 持續分心秒數