# LINE Bot 對話與手機設定

## 手機設定頁

1. 樹莓派執行 `python3 software/dashboard.py`，終端機會印出 `http://<樹莓派IP>:5000`。
2. 手機連上**同一個 Wi-Fi**，用瀏覽器開啟該網址。
3. 底部三個分頁：
   - **今日**：今天的統計與最近紀錄
   - **分析**：各科目的專注時間（今天、7 天、30 天）與每日分佈圖
   - **設定**：選擇下一顆蕃茄鐘的科目、調整專注／休息分鐘數與告狀門檻，以及新增或刪除科目

設定存在 SQLite 的 `settings` 表。`main.py` 開始蕃茄鐘時這樣讀取：

```python
from software.database import get_settings, start_session
s = get_settings()   # {'focus_min': 25, 'break_min': 5, 'current_subject': '數學', 'snitch_threshold': 3}
sid = start_session(planned_sec=s["focus_min"] * 60, task_name=s["current_subject"])
```

## LINE 對話指令

| 傳給機器人 | 回覆 |
| --- | --- |
| `今日` | 今天完成幾顆蕃茄鐘、專注多久、分心幾次 |
| `分析` | 最近 7 天各科目時間長條，以及最容易分心的科目 |
| `科目` | 科目列表 |
| `新增科目 數學`、`刪除科目 數學` | 管理科目 |
| `切換 數學` | 下一顆蕃茄鐘改讀這科 |
| `設定` | 目前設定 |
| `專注 25`、`休息 5` | 修改分鐘數 |
| `我的ID` | 回傳你的 LINE User ID（可填進 `.env` 的 `LINE_USER_ID`） |
| 其他文字 | 顯示指令說明 |

不連 LINE 也能先在終端機測試：`python -m software.line_bot 分析`

## 串接 LINE 的步驟

1. 到 [LINE Developers](https://developers.line.biz/) 建立 **Messaging API** channel。
2. 把 **Channel secret** 和 **Channel access token** 填進 `.env` 的 `LINE_CHANNEL_SECRET`、`LINE_CHANNEL_ACCESS_TOKEN`。
3. LINE 只能把訊息送到 **公開的 HTTPS 網址**，但樹莓派在家裡的區網，所以要開一條通道：

   ```
   # 二擇一
   cloudflared tunnel --url http://localhost:5000
   ngrok http 5000
   ```

   通道會給你一個 `https://xxxx.trycloudflare.com`（或 ngrok 網址）。
4. 在 LINE Developers 的 Messaging API 分頁：
   - Webhook URL 填 `https://xxxx.trycloudflare.com/callback`，按 **Verify**，應顯示 Success
   - 開啟 **Use webhook**
   - 在 LINE Official Account Manager 關閉「自動回應訊息」，否則官方的預設回覆會跟機器人重複
5. 用手機掃 channel 的 QR code 加好友，傳 `今日` 測試。

> cloudflared／ngrok 免費版的網址每次重開都會改變，改變後要回第 4 步更新 Webhook URL。
