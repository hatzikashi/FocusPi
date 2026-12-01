"""
vision/camera.py — 鏡頭擷取

優先使用樹莓派鏡頭（Picamera2）；沒有的話改用 USB 攝影機或筆電鏡頭。
read() 一律回傳 OpenCV 使用的 BGR 影格（numpy array），讀不到時回傳 None。
"""

import os

import cv2


class Camera:
    def __init__(self, width=640, height=480, usb_index=None, prefer_picamera=True):
        self.picam = None
        self.cap = None
        usb_index = int(os.getenv("VISION_CAMERA_INDEX", 0)) if usb_index is None else usb_index

        if prefer_picamera:
            try:
                from picamera2 import Picamera2
                self.picam = Picamera2()
                cfg = self.picam.create_preview_configuration(
                    main={"size": (width, height), "format": "RGB888"})
                self.picam.configure(cfg)
                self.picam.start()
                self.source = "picamera2"
                return
            except Exception:
                self.picam = None

        # Windows 用 DirectShow 開鏡頭比較快
        if os.name == "nt":
            self.cap = cv2.VideoCapture(usb_index, cv2.CAP_DSHOW)
        else:
            self.cap = cv2.VideoCapture(usb_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if not self.cap.isOpened():
            raise RuntimeError(
                f"找不到鏡頭：Picamera2 與 USB 攝影機（index {usb_index}）都無法開啟。"
                "請確認鏡頭沒有被其他程式佔用。")
        self.source = f"usb:{usb_index}"

    def read(self):
        if self.picam is not None:
            # Picamera2 的 "RGB888" 實際記憶體排列是 BGR，可直接給 OpenCV 使用
            return self.picam.capture_array()
        ok, frame = self.cap.read()
        return frame if ok else None

    def close(self):
        if self.picam is not None:
            self.picam.stop()
            self.picam = None
        if self.cap is not None:
            self.cap.release()
            self.cap = None
