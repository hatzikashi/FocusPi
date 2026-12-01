"""
vision/detector.py — AI 視覺組對外唯一入口（組員 B）

給 main.py 使用的介面（依 README 介面契約）：

    from vision.detector import get_focus_status
    status = get_focus_status()     # "FOCUSED" / "PHONE" / "SLEEP" / "AWAY"

第一次呼叫時會自動開鏡頭並在背景執行緒持續辨識，之後每次呼叫都立即回傳。

其他選用函式（觸控螢幕可以用）：
    calibrate()          # 「校正」按鈕：使用者正對鏡頭坐好約 3 秒
    get_frame_jpeg()     # 帶標註的即時畫面（JPEG bytes），可顯示在觸控螢幕
    get_status_detail()  # 除錯用：狀態 + EAR、是否有臉、是否有手機等數值
    stop()               # 程式結束時釋放鏡頭

獨立測試（在專案根目錄執行）：
    python vision/detector.py            # 狀態改變時印出
    python vision/detector.py --debug    # 每秒印出狀態、原始判斷與 FPS
    python vision/detector.py --show     # 另開視窗顯示鏡頭畫面（按 q 離開）

防誤判秒數可在 .env 設定（測試時可改短）：
    VISION_PHONE_SEC=10   手機連續出現幾秒判定 PHONE
    VISION_SLEEP_SEC=5    閉眼／趴睡持續幾秒判定 SLEEP
    VISION_AWAY_SEC=30    看不到人幾秒判定 AWAY
    VISION_RECOVER_SEC=2  恢復正常幾秒後回到 FOCUSED
"""

import os
import sys
import threading
import time
from pathlib import Path

# 讓 `python vision/detector.py` 直接執行時也能 import shared/ 與 vision/
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
from dotenv import load_dotenv

from shared.contracts import FocusStatus
from vision.camera import Camera
from vision.phone_detector import PhoneDetector
from vision.sleep_detector import SleepDetector

load_dotenv()

PHONE_SEC = float(os.getenv("VISION_PHONE_SEC", 10))
SLEEP_SEC = float(os.getenv("VISION_SLEEP_SEC", 5))
AWAY_SEC = float(os.getenv("VISION_AWAY_SEC", 30))
RECOVER_SEC = float(os.getenv("VISION_RECOVER_SEC", 2))
PHONE_EVERY_N = int(os.getenv("VISION_PHONE_EVERY_N", 5))   # 物件偵測較耗 CPU，每 N 幀跑一次

STATUS_COLOR = {  # BGR
    FocusStatus.FOCUSED: (0, 180, 0),
    FocusStatus.PHONE: (0, 140, 255),
    FocusStatus.SLEEP: (200, 120, 0),
    FocusStatus.AWAY: (0, 0, 220),
}


class FocusDetector:
    def __init__(self, camera=None, sleep_detector=None, phone_detector=None):
        self.camera = camera or Camera()
        self.sleep = sleep_detector or SleepDetector()
        self.phone = phone_detector or PhoneDetector()

        self._lock = threading.Lock()
        self._thread = None
        self._running = False

        self._status = FocusStatus.FOCUSED
        self._status_since = time.time()
        self._timers = {"phone": None, "sleep": None, "away": None}
        self._last_distracted = 0.0
        self._phone_info = {"phone": False, "person": False, "phone_box": None}
        self._face_info = {}
        self._frame_i = 0
        self._fps = 0.0
        self._jpeg = None
        self._calib = None

    # ------------------------------------------------ 背景執行
    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="vision", daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        self.camera.close()
        self.sleep.close()
        self.phone.close()

    def _loop(self):
        count, t0 = 0, time.time()
        while self._running:
            frame = self.camera.read()
            if frame is None:
                time.sleep(0.05)
                continue
            self.process(frame)
            count += 1
            if time.time() - t0 >= 1.0:
                self._fps = count / (time.time() - t0)
                count, t0 = 0, time.time()

    # ------------------------------------------------ 單幀處理
    def process(self, frame, now=None):
        now = time.time() if now is None else now
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self._frame_i += 1

        face = self.sleep.analyze(rgb)
        if self.phone.available and self._frame_i % PHONE_EVERY_N == 1:
            self._phone_info = self.phone.detect(rgb)
        phone = self._phone_info

        with self._lock:
            if self._calib is not None and face["face"]:
                self._calib.append((face["ear"], face["pitch"]))

        # 原始條件（這一幀看起來像什麼）
        conds = {
            "phone": phone["phone"],
            # 閉眼，或看得到人卻看不到臉（趴睡）
            "sleep": face["eyes_closed"] or (not face["face"] and phone["person"]),
            # 看不到臉也看不到人
            "away": not face["face"] and not phone["person"],
        }
        for k, on in conds.items():
            if on:
                self._timers[k] = self._timers[k] or now
            else:
                self._timers[k] = None
        if any(conds.values()):
            self._last_distracted = now

        held = lambda k, sec: self._timers[k] is not None and now - self._timers[k] >= sec

        # 判定（優先序：離席 > 滑手機 > 打瞌睡 > 專注）
        new = None
        if held("away", AWAY_SEC):
            new = FocusStatus.AWAY
        elif held("phone", PHONE_SEC):
            new = FocusStatus.PHONE
        elif held("sleep", SLEEP_SEC):
            new = FocusStatus.SLEEP
        elif face["face"] and now - self._last_distracted >= RECOVER_SEC:
            new = FocusStatus.FOCUSED

        with self._lock:
            if new is not None and new != self._status:
                self._status, self._status_since = new, now
            self._face_info = face
            self._conds = conds
            self._jpeg = self._annotate(frame, face, phone)
        return self._status

    # ------------------------------------------------ 對外查詢
    def get_status(self):
        with self._lock:
            return self._status

    def get_detail(self):
        with self._lock:
            f = self._face_info
            return {
                "status": self._status.value,
                "since_sec": round(time.time() - self._status_since, 1),
                "face": f.get("face"),
                "ear": None if f.get("ear") is None else round(f["ear"], 3),
                "head_down": f.get("head_down"),
                "phone": self._phone_info["phone"],
                "person": self._phone_info["person"],
                "raw": dict(getattr(self, "_conds", {})),
                "fps": round(self._fps, 1),
                "phone_model": self.phone.available,
            }

    def get_jpeg(self):
        with self._lock:
            return self._jpeg

    def calibrate(self, seconds=3.0):
        with self._lock:
            self._calib = []
        time.sleep(seconds)
        with self._lock:
            samples, self._calib = self._calib, None
        if len(samples) < 5:
            return {"ok": False, "msg": "校正失敗：沒有偵測到臉，請正對鏡頭再試一次"}
        ears = sorted(s[0] for s in samples)
        pitches = sorted(s[1] for s in samples)
        self.sleep.set_baseline(ears[len(ears) // 2], pitches[len(pitches) // 2])
        return {"ok": True,
                "ear_threshold": round(self.sleep.ear_threshold, 3),
                "pitch_threshold": round(self.sleep.pitch_threshold, 3)}

    def _annotate(self, frame, face, phone):
        img = frame.copy()
        color = STATUS_COLOR[self._status]
        cv2.rectangle(img, (0, 0), (img.shape[1], 40), color, -1)
        cv2.putText(img, self._status.value, (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        info = f"EAR {face['ear']:.2f}" if face["face"] else "no face"
        if phone["person"]:
            info += "  person"
        cv2.putText(img, info, (10, img.shape[0] - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        if phone["phone_box"]:
            x, y, w, h = phone["phone_box"]
            cv2.rectangle(img, (x, y), (x + w, y + h), (0, 140, 255), 2)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return buf.tobytes() if ok else None


# ==================================================== 模組層級介面（給 main.py）
_detector = None
_init_lock = threading.Lock()


def start():
    """開鏡頭並開始背景辨識（get_focus_status 第一次被呼叫時也會自動執行）。"""
    global _detector
    with _init_lock:
        if _detector is None:
            _detector = FocusDetector()
            _detector.start()
    return _detector


def get_focus_status() -> str:
    """回傳 "FOCUSED" / "PHONE" / "SLEEP" / "AWAY" 其中之一（已經過防誤判緩衝）。"""
    return start().get_status().value


def get_status_detail() -> dict:
    return start().get_detail()


def calibrate(seconds: float = 3.0) -> dict:
    return start().calibrate(seconds)


def get_frame_jpeg():
    return start().get_jpeg()


def stop():
    global _detector
    with _init_lock:
        if _detector is not None:
            _detector.stop()
            _detector = None


# ==================================================== 獨立測試入口
def _cli():
    import argparse
    ap = argparse.ArgumentParser(description="FocusPi 視覺組獨立測試")
    ap.add_argument("--debug", action="store_true", help="每秒印出狀態、原始判斷與 FPS")
    ap.add_argument("--show", action="store_true", help="另開視窗顯示鏡頭畫面（按 q 離開）")
    ap.add_argument("--no-calib", action="store_true", help="跳過開頭的校正")
    args = ap.parse_args()

    det = start()
    print(f"鏡頭：{det.camera.source}｜手機模型：{'有' if det.phone.available else '無（略過手機偵測）'}")
    print(f"防誤判秒數：PHONE {PHONE_SEC}s / SLEEP {SLEEP_SEC}s / AWAY {AWAY_SEC}s")
    if not args.no_calib:
        print("3 秒後開始校正，請正對鏡頭坐好、眼睛自然張開…")
        time.sleep(3)
        print("校正結果：", calibrate())

    if args.show:
        import numpy as np

    last, last_print = None, 0.0
    try:
        while True:
            status = get_focus_status()
            if status != last:
                print(time.strftime("%H:%M:%S"), "狀態 →", status)
                last = status
            if args.debug and time.time() - last_print >= 1.0:
                print("  ", get_status_detail())
                last_print = time.time()
            if args.show:
                jpg = get_frame_jpeg()
                if jpg:
                    img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                    cv2.imshow("FocusPi vision", img)
                if cv2.waitKey(30) & 0xFF == ord("q"):
                    break
            else:
                time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        stop()
        if args.show:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    _cli()
