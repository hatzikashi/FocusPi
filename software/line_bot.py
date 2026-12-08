"""
software/line_bot.py — LINE Bot 對話指令與推播

1. 對話查詢：使用者在 LINE 傳文字給機器人，機器人回傳資訊
   （由 dashboard.py 的 /callback 接收 LINE webhook 後呼叫 handle_command）。
2. 主動推播：main.py 呼叫 send_snitch_alert() 或 push_text()。

不連 LINE 也能測試指令（在專案根目錄執行）：
    python -m software.line_bot 今日
    python -m software.line_bot 新增科目 數學
"""

import os
import sys

from dotenv import load_dotenv

from software import database as db

load_dotenv()

CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")
USER_ID = os.getenv("LINE_USER_ID", "")
SUPERVISOR_USER_ID = os.getenv("LINE_SUPERVISOR_USER_ID", "")

EVENT_LABEL = {"PHONE": "📱 滑手機", "SLEEP": "😴 打瞌睡", "AWAY": "🚶 離席", "MANUAL_PAUSE": "⏸ 手動暫停"}

HELP_TEXT = """🍅 FocusPi 指令
今日：今天的專注統計
分析：最近 7 天各科目時間
科目：列出所有科目
新增科目 數學
刪除科目 數學
切換 數學：下一顆蕃茄鐘讀這科
設定：目前設定
專注 25：專注改成 25 分鐘
休息 5：休息改成 5 分鐘
我的ID：查詢你的 LINE User ID"""


# === 對話指令 ===

def _fmt_min(minutes: float) -> str:
    minutes = round(minutes)
    return f"{minutes // 60} 小時 {minutes % 60} 分" if minutes >= 60 else f"{minutes} 分"


def _bar(value: float, max_value: float, width: int = 8) -> str:
    filled = round(width * value / max_value) if max_value else 0
    return "█" * filled + "░" * (width - filled)


def cmd_today() -> str:
    t = db.get_today_summary()
    lines = [
        f"📅 {t['date']} 今日專注",
        f"🍅 完成 {t['completed_sessions']} 顆蕃茄鐘",
        f"⏱ 有效專注 {_fmt_min(t['total_focus_min'])}",
    ]
    if t["events"]:
        lines.append("— 分心紀錄 —")
        for etype, info in t["events"].items():
            lines.append(f"{EVENT_LABEL.get(etype, etype)} {info['count']} 次")
    else:
        lines.append("今天還沒有分心，太強了 💪")
    return "\n".join(lines)


def cmd_analysis(days: int = 7) -> str:
    stats = db.get_subject_stats(days)
    if not stats:
        return f"最近 {days} 天還沒有專注紀錄，先開一顆蕃茄鐘吧 🍅"
    top = stats[0]["focus_min"]
    total = sum(s["focus_min"] for s in stats)
    lines = [f"📊 最近 {days} 天科目分析（共 {_fmt_min(total)}）"]
    for s in stats:
        lines.append(
            f"{s['subject']}\n{_bar(s['focus_min'], top)} {_fmt_min(s['focus_min'])}"
            f"・{s['sessions']} 顆・分心 {s['distractions']} 次"
        )
    worst = max(stats, key=lambda s: s["distractions"] / max(s["sessions"], 1))
    if worst["distractions"]:
        lines.append(f"⚠️ 最容易分心的科目：{worst['subject']}")
    return "\n".join(lines)


def cmd_subjects() -> str:
    subjects = db.list_subjects()
    current = db.get_settings()["current_subject"]
    if not subjects:
        return "還沒有科目，傳「新增科目 數學」來新增"
    lines = ["📚 科目列表"]
    for s in subjects:
        mark = " ← 目前" if s["name"] == current else ""
        lines.append(f"{s['emoji']} {s['name']}{mark}")
    return "\n".join(lines)


def cmd_add_subject(name: str) -> str:
    try:
        db.add_subject(name)
    except ValueError as e:
        return f"❌ {e}"
    return f"✅ 已新增科目「{name.strip()}」\n傳「切換 {name.strip()}」開始讀這科"


def cmd_delete_subject(name: str) -> str:
    match = next((s for s in db.list_subjects() if s["name"] == name.strip()), None)
    if not match:
        return f"❌ 找不到科目「{name}」"
    db.delete_subject(match["id"])
    return f"🗑 已刪除科目「{match['name']}」（舊紀錄會保留）"


def cmd_switch(name: str) -> str:
    name = name.strip()
    if name not in {s["name"] for s in db.list_subjects()}:
        return f"❌ 找不到科目「{name}」，先傳「新增科目 {name}」"
    db.update_settings({"current_subject": name})
    return f"🔄 下一顆蕃茄鐘科目：{name}"


def cmd_settings() -> str:
    s = db.get_settings()
    return (
        "⚙️ 目前設定\n"
        f"科目：{s['current_subject']}\n"
        f"專注：{s['focus_min']} 分鐘\n"
        f"休息：{s['break_min']} 分鐘\n"
        f"告狀門檻：分心 {s['snitch_threshold']} 次"
    )


def cmd_set_minutes(key: str, label: str, value: str) -> str:
    try:
        minutes = int(value)
        if not 1 <= minutes <= 180:
            raise ValueError
    except ValueError:
        return f"❌ 請輸入 1～180 的分鐘數，例如「{label} 25」"
    db.update_settings({key: minutes})
    return f"✅ {label}時間改成 {minutes} 分鐘"


def handle_command(text: str, user_id: str = "") -> str:
    """解析使用者傳來的文字，回傳要回覆的文字"""
    text = text.strip()
    cmd, _, arg = text.partition(" ")
    arg = arg.strip()

    if cmd in ("今日", "今天", "today"):
        return cmd_today()
    if cmd in ("分析", "本週", "統計"):
        return cmd_analysis()
    if cmd in ("科目", "科目列表"):
        return cmd_subjects()
    if cmd == "新增科目" and arg:
        return cmd_add_subject(arg)
    if cmd == "刪除科目" and arg:
        return cmd_delete_subject(arg)
    if cmd in ("切換", "讀") and arg:
        return cmd_switch(arg)
    if cmd == "設定":
        return cmd_settings()
    if cmd == "專注" and arg:
        return cmd_set_minutes("focus_min", "專注", arg)
    if cmd == "休息" and arg:
        return cmd_set_minutes("break_min", "休息", arg)
    if cmd in ("我的ID", "我的id", "id"):
        return f"你的 LINE User ID：\n{user_id or '（請在 LINE 對話中查詢）'}\n可填到 .env 的 LINE_USER_ID"
    return HELP_TEXT


# === 主動推播（main.py 呼叫）===

def push_text(to: str, text: str) -> bool:
    """推播文字給指定使用者；沒設定權杖時只印在終端機"""
    if not CHANNEL_ACCESS_TOKEN or not to:
        print(f"[LINE 未設定，略過推播] {text}")
        return False
    from linebot.v3.messaging import (
        ApiClient, Configuration, MessagingApi, PushMessageRequest, TextMessage,
    )
    with ApiClient(Configuration(access_token=CHANNEL_ACCESS_TOKEN)) as client:
        MessagingApi(client).push_message(
            PushMessageRequest(to=to, messages=[TextMessage(text=text)])
        )
    return True


def send_snitch_alert(distraction_count: int) -> bool:
    """單次蕃茄鐘分心超過門檻時，通知監督的朋友（沒設定朋友就通知自己）"""
    subject = db.get_settings()["current_subject"]
    text = f"🚨 告狀！正在讀「{subject}」的人這顆蕃茄鐘已經分心 {distraction_count} 次了，快去提醒一下！"
    return push_text(SUPERVISOR_USER_ID or USER_ID, text)


def send_daily_report() -> bool:
    """推播今日日報給自己"""
    return push_text(USER_ID, cmd_today())


if __name__ == "__main__":
    db.init_db()
    print(handle_command(" ".join(sys.argv[1:]) or "說明"))
