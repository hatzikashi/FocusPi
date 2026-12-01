import os
from flask import Flask, jsonify, render_template
from dotenv import load_dotenv
from software.database import init_db, get_today_summary, get_recent_sessions

load_dotenv()

app = Flask(__name__)


@app.route("/")
def index():
    """儀表板主畫面"""
    return render_template("index.html")


@app.route("/api/dashboard")
def api_dashboard():
    """提供今日統計與歷史紀錄的 JSON API"""
    return jsonify({
        "today": get_today_summary(),
        "recent_sessions": get_recent_sessions(limit=10),
    })


if __name__ == "__main__":
    init_db()
    host = os.getenv("DASHBOARD_HOST", "0.0.0.0")
    port = int(os.getenv("DASHBOARD_PORT", 5000))
    app.run(host=host, port=port, debug=True)