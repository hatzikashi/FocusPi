import os
import requests
from dotenv import load_dotenv

load_dotenv()

AWS_SYNC_URL = os.getenv("AWS_SYNC_URL", "").strip()
AWS_API_KEY = os.getenv("AWS_API_KEY", "").strip()


def push_record(payload: dict) -> bool:
    """將單筆紀錄送到 AWS Lambda 存入 DynamoDB（失敗不中斷主程式）"""
    if not AWS_SYNC_URL or not AWS_API_KEY:
        return False

    try:
        res = requests.post(
            AWS_SYNC_URL,
            json=payload,
            headers={"x-api-key": AWS_API_KEY},
            timeout=5,
        )
        if res.status_code == 200:
            return True
        print(f"[AWS Sync] 上傳失敗 ({res.status_code}): {res.text}")
        return False
    except requests.RequestException as e:
        print(f"[AWS Sync] 連線異常，已略過雲端同步: {e}")
        return False