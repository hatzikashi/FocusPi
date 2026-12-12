import os
import socket
import sys
from pathlib import Path

# 讓 `python software/dashboard.py` 直接執行時也能 import software/
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request

from software import database as db
from software import line_bot

load_dotenv()

app = Flask(__name__)


@app.route("/")
def index():
    """儀表板主畫面（手機、電腦都可開）"""
    return render_template("index.html")


@app.route("/api/dashboard")
def api_dashboard():
    """提供今日統計與歷史紀錄的 JSON API"""
    return jsonify({
        "today": db.get_today_summary(),
        "recent_sessions": db.get_recent_sessions(limit=10),
    })


# === 手機設定頁 API ===

@app.route("/api/subjects", methods=["GET"])
def api_list_subjects():
    return jsonify(db.list_subjects())


@app.route("/api/subjects", methods=["POST"])
def api_add_subject():
    body = request.get_json(silent=True) or {}
    try:
        sid = db.add_subject(
            body.get("name", ""),
            color=body.get("color", "#2563eb"),
            emoji=body.get("emoji", "📘"),
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"id": sid}), 201


@app.route("/api/subjects/<int:subject_id>", methods=["DELETE"])
def api_delete_subject(subject_id):
    db.delete_subject(subject_id)
    return "", 204


@app.route("/api/settings", methods=["GET"])
def api_get_settings():
    return jsonify(db.get_settings())


@app.route("/api/settings", methods=["PUT"])
def api_update_settings():
    try:
        return jsonify(db.update_settings(request.get_json(silent=True) or {}))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/stats/subjects")
def api_subject_stats():
    days = request.args.get("days", 7, type=int)
    return jsonify({
        "subjects": db.get_subject_stats(days),
        "daily": db.get_daily_subject_minutes(days),
    })


# === LINE Bot webhook：使用者傳訊息 → 回覆資訊 ===

@app.route("/callback", methods=["POST"])
def line_callback():
    if not (line_bot.CHANNEL_SECRET and line_bot.CHANNEL_ACCESS_TOKEN):
        abort(503, "LINE 尚未設定（請填 .env 的 LINE_CHANNEL_SECRET 與 LINE_CHANNEL_ACCESS_TOKEN）")

    from linebot.v3 import WebhookParser
    from linebot.v3.exceptions import InvalidSignatureError
    from linebot.v3.messaging import (
        ApiClient, Configuration, MessagingApi, ReplyMessageRequest, TextMessage,
    )
    from linebot.v3.webhooks import MessageEvent, TextMessageContent

    signature = request.headers.get("X-Line-Signature", "")
    try:
        events = WebhookParser(line_bot.CHANNEL_SECRET).parse(
            request.get_data(as_text=True), signature
        )
    except InvalidSignatureError:
        abort(400, "簽章錯誤")

    with ApiClient(Configuration(access_token=line_bot.CHANNEL_ACCESS_TOKEN)) as client:
        api = MessagingApi(client)
        for event in events:
            if isinstance(event, MessageEvent) and isinstance(event.message, TextMessageContent):
                reply = line_bot.handle_command(event.message.text, event.source.user_id)
                api.reply_message(ReplyMessageRequest(
                    reply_token=event.reply_token,
                    messages=[TextMessage(text=reply)],
                ))
    return "OK"


def _lan_ip() -> str:
    """找出樹莓派在區網的 IP，方便手機連線"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))   # 不會真的送封包，只用來決定對外網卡
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    db.init_db()
    host = os.getenv("DASHBOARD_HOST", "0.0.0.0")
    port = int(os.getenv("DASHBOARD_PORT", 5000))
    print(f"📱 手機請連同一個 Wi-Fi，打開 http://{_lan_ip()}:{port}")
    app.run(host=host, port=port, debug=True)
