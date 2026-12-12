"""
vision/phone_detector.py — 輕量化物件偵測（cell phone、person）

使用 MediaPipe Object Detector + EfficientDet-Lite0（COCO 資料集訓練，含手機與人）。
模型檔放在 vision/models/efficientdet_lite0.tflite；沒有模型檔時 available = False，
detector.py 會自動略過手機偵測，其餘功能照常運作。

- phone：畫面中有手機 → 滑手機
- person：看得到人但看不到臉 → 可能是趴睡（不是離席）
"""

import os

import mediapipe as mp

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "models", "efficientdet_lite0.tflite")

PHONE_SCORE = 0.35
PERSON_SCORE = 0.5


class PhoneDetector:
    def __init__(self, model_path=MODEL_PATH):
        self._det = None
        if not os.path.exists(model_path):
            return
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision
        opts = vision.ObjectDetectorOptions(
            base_options=mp_python.BaseOptions(model_asset_path=model_path),
            score_threshold=min(PHONE_SCORE, PERSON_SCORE),
            max_results=5,
            category_allowlist=["cell phone", "person"])
        self._det = vision.ObjectDetector.create_from_options(opts)

    @property
    def available(self):
        return self._det is not None

    def detect(self, rgb):
        """輸入 RGB 影格，回傳 {"phone": bool, "person": bool, "phone_box": (x, y, w, h) 或 None}"""
        out = {"phone": False, "person": False, "phone_box": None}
        if self._det is None:
            return out
        result = self._det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        for d in result.detections:
            cat = d.categories[0]
            if cat.category_name == "cell phone" and cat.score >= PHONE_SCORE:
                out["phone"] = True
                b = d.bounding_box
                out["phone_box"] = (b.origin_x, b.origin_y, b.width, b.height)
            elif cat.category_name == "person" and cat.score >= PERSON_SCORE:
                out["person"] = True
        return out

    def close(self):
        if self._det is not None:
            self._det.close()
