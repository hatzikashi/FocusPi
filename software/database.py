import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv
from software.aws_sync import push_record

load_dotenv()
DB_PATH = os.getenv("DB_PATH", "data/focus_pi.db")


def get_connection() -> sqlite3.Connection:
    """取得資料庫連線，並設定回傳格式為可用欄位名稱存取的 Row"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """初始化資料庫與兩張資料表（若已存在則略過）"""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT NOT NULL DEFAULT '一般專注',
                planned_sec INTEGER NOT NULL,
                actual_sec INTEGER DEFAULT 0,
                start_time TEXT NOT NULL,
                end_time TEXT,
                status TEXT NOT NULL DEFAULT 'IN_PROGRESS'
            );
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                duration_sec INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
        """)


def start_session(planned_sec: int = 1500, task_name: str = "一般專注") -> int:
    """開始一場新的蕃茄鐘，回傳這場的 session_id 給組員 A 記錄"""
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sessions (task_name, planned_sec, start_time, status)
            VALUES (?, ?, ?, 'IN_PROGRESS')
            """,
            (task_name, planned_sec, now),
        )
        return cursor.lastrowid


def log_event(session_id: int, event_type: str, duration_sec: int = 0) -> None:
    """記錄一次分心或中斷事件（PHONE / SLEEP / AWAY / MANUAL_PAUSE）"""
    now = datetime.now().isoformat(timespec="seconds")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO events (session_id, event_type, timestamp, duration_sec)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, event_type, now, duration_sec),
        )

        push_record({
            "date": now[:10],
            "record_id": f"EVENT#{now}#S{session_id}",
            "type": "EVENT",
            "session_id": session_id,
            "event_type": event_type,
            "duration_sec": duration_sec,
            "timestamp": now,
        })


def end_session(session_id: int, actual_sec: int, completed: bool = True) -> None:
    """結束蕃茄鐘，更新實際專注秒數與最終狀態"""
    now = datetime.now().isoformat(timespec="seconds")
    status = "COMPLETED" if completed else "ABORTED"
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE sessions
            SET actual_sec = ?, end_time = ?, status = ?
            WHERE id = ?
            """,
            (actual_sec, now, status, session_id),
        )

        push_record({
            "date": now[:10],
            "record_id": f"SESSION#{session_id}",
            "type": "SESSION",
            "session_id": session_id,
            "actual_sec": actual_sec,
            "status": status,
            "end_time": now,
        })


def get_today_summary() -> dict:
    """查詢今日專注總結（供 LINE Bot 日報與儀表板使用）"""
    today_prefix = datetime.now().strftime("%Y-%m-%d") + "%"
    with get_connection() as conn:
        session_row = conn.execute(
            """
            SELECT
                COUNT(CASE WHEN status = 'COMPLETED' THEN 1 END) AS completed_count,
                COALESCE(SUM(actual_sec), 0) AS total_focus_sec
            FROM sessions
            WHERE start_time LIKE ?
            """,
            (today_prefix,),
        ).fetchone()

        event_rows = conn.execute(
            """
            SELECT event_type, COUNT(*) AS cnt, COALESCE(SUM(duration_sec), 0) AS total_sec
            FROM events
            WHERE timestamp LIKE ?
            GROUP BY event_type
            """,
            (today_prefix,),
        ).fetchall()

    events_summary = {
        row["event_type"]: {"count": row["cnt"], "total_sec": row["total_sec"]}
        for row in event_rows
    }

    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "completed_sessions": session_row["completed_count"],
        "total_focus_min": round(session_row["total_focus_sec"] / 60, 1),
        "events": events_summary,
    }

def get_recent_sessions(limit: int = 10) -> list[dict]:
    """查詢最近幾場蕃茄鐘與各場分心次數（供儀表板表格顯示）"""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                s.id,
                s.task_name,
                s.planned_sec,
                s.actual_sec,
                s.start_time,
                s.status,
                COUNT(e.id) AS distraction_count
            FROM sessions s
            LEFT JOIN events e ON s.id = e.session_id
            GROUP BY s.id
            ORDER BY s.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]

# === 獨立測試區：直接執行這支檔案時，塞入一筆假資料驗證 ===
if __name__ == "__main__":
    init_db()
    print("1. 資料庫初始化成功！")

    sid = start_session(planned_sec=1500, task_name="測試讀書項目")
    print(f"2. 已建立新蕃茄鐘，session_id = {sid}")

    log_event(sid, "PHONE", duration_sec=15)
    log_event(sid, "SLEEP", duration_sec=40)
    log_event(sid, "PHONE", duration_sec=10)
    print("3. 已寫入 3 筆模擬分心事件（滑手機 2 次、打瞌睡 1 次）")

    end_session(sid, actual_sec=1435, completed=True)
    print("4. 已結束蕃茄鐘")

    summary = get_today_summary()
    print("5. 今日統計結果：", summary)