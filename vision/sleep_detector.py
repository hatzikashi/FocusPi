"""
vision/sleep_detector.py — 臉部、閉眼（EAR）與低頭偵測

使用 MediaPipe Face Mesh 的 478 個臉部特徵點：
- EAR（Eye Aspect Ratio，眼睛開合比例）：閉眼時接近 0
- pitch：鼻尖在「兩眼 → 下巴」之間的垂直位置比例，低頭時變大

支援兩種 MediaPipe：
- 0.10.21 以前：使用 mp.solutions.face_mesh（不需要額外模型檔）
- 較新版本：改用 Tasks API，需要 vision/models/face_landmarker.task
"""

import math
import os

import mediapipe as mp

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
FACE_MODEL = os.path.join(MODEL_DIR, "face_landmarker.task")

LEFT_EYE = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33, 160, 158, 133, 153, 144]
NOSE, CHIN, EYE_L, EYE_R = 1, 152, 263, 33

EAR_DEFAULT = 0.21      # 沒校正時的閉眼門檻
EAR_RATIO = 0.75        # 校正後：低於「張眼平均 × 0.75」視為閉眼
PITCH_DEFAULT = 0.62    # 沒校正時的低頭門檻
PITCH_DELTA = 0.12      # 校正後：高於「正常坐姿 + 0.12」視為低頭


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def eye_aspect_ratio(pts):
    p1, p2, p3, p4, p5, p6 = pts
    return (_dist(p2, p6) + _dist(p3, p5)) / (2.0 * _dist(p1, p4) + 1e-6)


class SleepDetector:
    def __init__(self):
        self.ear_threshold = EAR_DEFAULT
        self.pitch_threshold = PITCH_DEFAULT

        if hasattr(mp, "solutions"):
            self._mode = "solutions"
            self._mesh = mp.solutions.face_mesh.FaceMesh(
                max_num_faces=1, refine_landmarks=True,
                min_detection_confidence=0.5, min_tracking_confidence=0.5)
        elif os.path.exists(FACE_MODEL):
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision
            self._mode = "tasks"
            opts = vision.FaceLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=FACE_MODEL),
                num_faces=1)
            self._mesh = vision.FaceLandmarker.create_from_options(opts)
        else:
            raise RuntimeError(
                f"MediaPipe {mp.__version__} 沒有 mp.solutions，且找不到 {FACE_MODEL}。\n"
                "解法一（建議）：pip install \"mediapipe==0.10.21\" \"numpy<2\"\n"
                "解法二：下載 face_landmarker.task 放到 vision/models/")

    def _landmarks(self, rgb):
        if self._mode == "solutions":
            res = self._mesh.process(rgb)
            return res.multi_face_landmarks[0].landmark if res.multi_face_landmarks else None
        res = self._mesh.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        return res.face_landmarks[0] if res.face_landmarks else None

    def analyze(self, rgb):
        """輸入 RGB 影格，回傳這一幀的臉部分析結果。"""
        h, w = rgb.shape[:2]
        lm = self._landmarks(rgb)
        if lm is None:
            return {"face": False, "ear": None, "pitch": None,
                    "eyes_closed": False, "head_down": False}

        px = lambda i: (lm[i].x * w, lm[i].y * h)
        ear = (eye_aspect_ratio([px(i) for i in LEFT_EYE]) +
               eye_aspect_ratio([px(i) for i in RIGHT_EYE])) / 2
        eye_y = (lm[EYE_L].y + lm[EYE_R].y) / 2
        pitch = (lm[NOSE].y - eye_y) / (lm[CHIN].y - eye_y + 1e-6)
        return {"face": True, "ear": ear, "pitch": pitch,
                "eyes_closed": ear < self.ear_threshold,
                "head_down": pitch > self.pitch_threshold}

    def set_baseline(self, ear, pitch):
        """用「正常坐姿、眼睛張開」時量到的數值設定個人化門檻。"""
        self.ear_threshold = ear * EAR_RATIO
        self.pitch_threshold = pitch + PITCH_DELTA

    def close(self):
        try:
            self._mesh.close()
        except Exception:
            pass
