# FocusPi 資料庫結構說明

本專案使用輕量級的 **SQLite** 作為本機資料庫，檔案預設存放於 `data/focus_pi.db`（由 `.env` 中的 `DB_PATH` 控制，且已被 `.gitignore` 排除，不會提交至 GitHub）。

資料庫採 **一對多（1:N）** 關聯設計，拆分為「專注場次（`sessions`）」與「行為／中斷事件（`events`）」兩張資料表，方便日後進行時間軸分析與分心統計。

```
sessions (1) ──────< (N) events
  id (PK)              session_id (FK)
```

## 1. `sessions`（專注場次表）

每次按下實體按鈕開始一顆蕃茄鐘時建立一筆紀錄，結束或中途放棄時更新該筆資料。

| 欄位名稱 | SQLite 型態 | 預設值 / 約束 | 說明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 場次編號（自動遞增，唯一識別碼）。 |
| `task_name` | `TEXT` | `NOT NULL DEFAULT '一般專注'` | 專注項目名稱（例如：`讀密碼學`、`寫微積分`）。 |
| `planned_sec` | `INTEGER` | `NOT NULL` | 預計專注秒數（例如：`1500` 代表 25 分鐘）。 |
| `actual_sec` | `INTEGER` | `DEFAULT 0` | 實際有效專注秒數（扣除離席或暫停後的時間）。 |
| `start_time` | `TEXT` | `NOT NULL` | 開始時間，ISO 8601 字串（如 `2026-12-01T14:30:00`）。 |
| `end_time` | `TEXT` | `NULL`（進行中） | 結束時間，ISO 8601 字串；結束時才寫入。 |
| `status` | `TEXT` | `NOT NULL DEFAULT 'IN_PROGRESS'` | 場次最終狀態（見下方說明）。 |

### `status` 欄位允許值

- `IN_PROGRESS`：蕃茄鐘正在進行中（預設值）。
- `COMPLETED`：順利完成該次蕃茄鐘。
- `ABORTED`：中途手動放棄或異常中斷。

## 2. `events`（行為與中斷紀錄表）

在某場蕃茄鐘進行期間，由 AI 鏡頭偵測到的分心行為，或使用者離席／手動暫停的紀錄。當對應的 `sessions` 紀錄被刪除時，相關事件會透過 `ON DELETE CASCADE` 一併刪除。

| 欄位名稱 | SQLite 型態 | 預設值 / 約束 | 說明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | 事件編號（自動遞增）。 |
| `session_id` | `INTEGER` | `NOT NULL`、`FOREIGN KEY` | 對應 `sessions.id`，標記此事件發生在哪一場蕃茄鐘。 |
| `event_type` | `TEXT` | `NOT NULL` | 事件類型（見下方說明）。 |
| `timestamp` | `TEXT` | `NOT NULL` | 事件發生時間，ISO 8601 字串（如 `2026-12-01T14:42:15`）。 |
| `duration_sec` | `INTEGER` | `NOT NULL DEFAULT 0` | 該次分心或中斷持續的秒數。 |

### `event_type` 欄位允許值

- `PHONE`：鏡頭偵測到滑手機。
- `SLEEP`：鏡頭偵測到打瞌睡／閉眼過久／趴睡。
- `AWAY`：鏡頭偵測到離席無人（自動暫停）。
- `MANUAL_PAUSE`：使用者手動按下暫停按鈕。

## 3. 對應 Python 函式速查（`software/database.py`）

| 函式名稱 | 用途 | 主要參數與回傳值 |
| --- | --- | --- |
| `init_db()` | 初始化資料庫與建立資料表 | 無參數；程式啟動時呼叫一次即可。 |
| `start_session(planned_sec, task_name)` | 開始新蕃茄鐘 | 回傳新建的 `session_id (int)` 供後續紀錄使用。 |
| `log_event(session_id, event_type, duration_sec)` | 寫入分心或中斷事件 | 需傳入 `session_id`、事件類型字串與持續秒數。 |
| `end_session(session_id, actual_sec, completed)` | 結算並結束蕃茄鐘 | `completed=True` 記為 `COMPLETED`，`False` 記為 `ABORTED`。 |
| `get_today_summary()` | 取得今日專注與分心統計 | 回傳 `dict`，包含今日完成場次、總專注分鐘數與各類事件次數／秒數。 |

## 4. 本機測試指令

在專案根目錄啟動 `(venv)` 後執行以下指令，即可自動建表並寫入模擬資料進行驗證：

```
python -m software.database
```