"""
games/common.py — 小遊戲共用工具：兩顆按鈕輸入、梗圖載入、中文字型、音效合成、最高分紀錄

按鈕對應（三種輸入方式可同時用）：
    按鈕 A：麵包板 GPIO（預設 BCM 17）／鍵盤 空白鍵、←、Z／觸控螢幕左半邊
    按鈕 B：麵包板 GPIO（預設 BCM 27）／鍵盤 Enter、→、X／觸控螢幕右半邊
    兩顆同時長按 1.5 秒：回選單；鍵盤 Esc 也可以

麵包板接法（兩顆都一樣）：按鈕一腳接 GPIO，另一腳接 GND，不用電阻（使用內建上拉）。
腳位可在 .env 改：GAME_BUTTON_A_PIN=17、GAME_BUTTON_B_PIN=27
"""

import json
import math
import os
from pathlib import Path

import pygame
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
MEME_DIR = ROOT / "assets" / "memes"
AUDIO_DIR = ROOT / "assets" / "audio"
SCORE_FILE = ROOT / "data" / "game_scores.json"

WIDTH, HEIGHT = 800, 480          # 樹莓派 7 吋觸控螢幕解析度
FPS = 60
HOLD_TO_EXIT_SEC = 1.5

# 配色（深色、霓虹感）
BG = (24, 20, 48)
INK = (245, 243, 255)
MUTED = (150, 145, 190)
PINK = (255, 92, 168)
CYAN = (64, 224, 240)
YELLOW = (255, 214, 64)
GREEN = (96, 230, 140)
RED = (255, 84, 84)


# === 按鈕輸入 ===

class Buttons:
    """把 GPIO 按鈕、鍵盤、觸控統一成 A / B 兩顆按鈕。

    每一幀呼叫 update(events)，之後可讀：
        pressed_a / pressed_b   這一幀「剛按下」
        held_a / held_b         目前「按住中」
        exit_requested          Esc 或兩顆同時長按
    """

    KEYS_A = (pygame.K_SPACE, pygame.K_LEFT, pygame.K_z, pygame.K_UP)
    KEYS_B = (pygame.K_RETURN, pygame.K_RIGHT, pygame.K_x, pygame.K_DOWN)

    def __init__(self):
        self.gpio_a = self.gpio_b = None
        try:
            from gpiozero import Button
            self.gpio_a = Button(int(os.getenv("GAME_BUTTON_A_PIN", 17)), pull_up=True, bounce_time=0.02)
            self.gpio_b = Button(int(os.getenv("GAME_BUTTON_B_PIN", 27)), pull_up=True, bounce_time=0.02)
            print("🎮 已連接麵包板按鈕")
        except Exception:
            print("🎮 沒有偵測到 GPIO，使用鍵盤（A＝空白鍵／←，B＝Enter／→，Esc 離開）")
        self._prev_a = self._prev_b = False
        self._touch_a = self._touch_b = False
        self._both_since = None
        self.pressed_a = self.pressed_b = False
        self.held_a = self.held_b = False
        self.exit_requested = False

    def update(self, events, now):
        self.exit_requested = False
        tapped_a = tapped_b = False
        for e in events:
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.exit_requested = True
            elif e.type == pygame.KEYDOWN and e.key in self.KEYS_A:
                tapped_a = True
            elif e.type == pygame.KEYDOWN and e.key in self.KEYS_B:
                tapped_b = True
            elif e.type == pygame.MOUSEBUTTONDOWN:
                if e.pos[0] < WIDTH // 2:
                    self._touch_a = True
                else:
                    self._touch_b = True
            elif e.type == pygame.MOUSEBUTTONUP:
                self._touch_a = self._touch_b = False

        keys = pygame.key.get_pressed()
        a = any(keys[k] for k in self.KEYS_A) or self._touch_a or bool(self.gpio_a and self.gpio_a.is_pressed)
        b = any(keys[k] for k in self.KEYS_B) or self._touch_b or bool(self.gpio_b and self.gpio_b.is_pressed)

        # 按鍵事件也算（很快點一下、或 get_pressed 沒抓到時）
        self.pressed_a = (a and not self._prev_a) or (tapped_a and not self._prev_a)
        self.pressed_b = (b and not self._prev_b) or (tapped_b and not self._prev_b)
        a, b = a or tapped_a, b or tapped_b
        self.held_a, self.held_b = a, b
        self._prev_a, self._prev_b = a, b

        if a and b:
            self._both_since = self._both_since or now
            if now - self._both_since >= HOLD_TO_EXIT_SEC:
                self.exit_requested = True
                self._both_since = None
        else:
            self._both_since = None

    def close(self):
        for btn in (self.gpio_a, self.gpio_b):
            if btn:
                btn.close()


# === 字型 ===

_FONT_NAMES = "notosanscjktc,notosanscjk,notosanstc,microsoftjhenghei,microsoftjhengheiui,pingfangtc,heitc,wenquanyimicrohei,droidsansfallback"
_font_cache = {}


def font(size: int, bold: bool = True) -> pygame.font.Font:
    """可顯示中文的字型（樹莓派請先 sudo apt install fonts-noto-cjk）"""
    key = (size, bold)
    if key not in _font_cache:
        _font_cache[key] = pygame.font.SysFont(_FONT_NAMES, size, bold=bold)
    return _font_cache[key]


def draw_text(surface, text, size, color, center=None, topleft=None, shadow=True):
    img = font(size).render(text, True, color)
    rect = img.get_rect(center=center) if center else img.get_rect(topleft=topleft)
    if shadow:
        surface.blit(font(size).render(text, True, (0, 0, 0)), rect.move(2, 3))
    surface.blit(img, rect)
    return rect


# === 梗圖載入 ===

def load_meme(names, height, fallback_color, face="happy"):
    """依序找 assets/memes/<name>.png/.jpg/.gif，縮放到指定高度；
    都找不到時畫一個有表情的圓形當替身。"""
    for name in ([names] if isinstance(names, str) else names):
        for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            path = MEME_DIR / f"{name}{ext}"
            if path.exists():
                img = pygame.image.load(str(path)).convert_alpha()
                if _is_opaque(img):
                    return make_sticker(img, height)
                w = max(1, round(img.get_width() * height / img.get_height()))
                return pygame.transform.smoothscale(img, (w, height))
    return placeholder_face(height, fallback_color, face)


def _is_opaque(img) -> bool:
    """四個角都不透明 → 判定是有背景的圖（沒去背）"""
    w, h = img.get_size()
    return all(img.get_at((x, y)).a == 255 for x in (0, w - 1) for y in (0, h - 1))


def make_sticker(img, size, center=(0.5, 0.42), crop=0.66):
    """有背景的梗圖 → 圓形貼紙頭像（白邊＋陰影）。
    center：裁切中心（梗圖的臉通常在中間偏上）；crop：裁切邊長佔短邊比例"""
    w, h = img.get_size()
    side = int(min(w, h) * crop)
    cx = min(max(int(w * center[0]), side // 2), w - side // 2)
    cy = min(max(int(h * center[1]), side // 2), h - side // 2)
    square = img.subsurface((cx - side // 2, cy - side // 2, side, side)).copy()

    border = max(3, size // 16)
    inner = size - border * 2
    face_img = pygame.transform.smoothscale(square, (inner, inner))
    mask = pygame.Surface((inner, inner), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (inner // 2, inner // 2), inner // 2)
    face_img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    sticker = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(sticker, (255, 255, 255), (size // 2, size // 2), size // 2)
    sticker.blit(face_img, (border, border))
    return sticker


def load_meme_set(prefix, height, colors, faces=("happy",)):
    """載入一組梗圖：prefix1、prefix2… 或單一 prefix；回傳 list"""
    found = []
    for i in range(1, 10):
        for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            if (MEME_DIR / f"{prefix}{i}{ext}").exists():
                found.append(load_meme(f"{prefix}{i}", height, colors[0]))
                break
    if not found and any((MEME_DIR / f"{prefix}{ext}").exists() for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")):
        found.append(load_meme(prefix, height, colors[0]))
    if not found:
        found = [placeholder_face(height, c, faces[i % len(faces)]) for i, c in enumerate(colors)]
    return found


def placeholder_face(size, color, face="happy"):
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    r = size // 2
    pygame.draw.circle(s, color, (r, r), r)
    pygame.draw.circle(s, (255, 255, 255), (r, r), r, max(2, size // 20))
    eye_y, eye_dx, eye_r = int(size * 0.4), int(size * 0.18), max(2, size // 12)
    for dx in (-eye_dx, eye_dx):
        if face == "dead":
            d = eye_r
            for sx in (-1, 1):
                pygame.draw.line(s, (20, 20, 30), (r + dx - d, eye_y - d * sx), (r + dx + d, eye_y + d * sx), 3)
        else:
            pygame.draw.circle(s, (20, 20, 30), (r + dx, eye_y), eye_r)
    mouth = pygame.Rect(0, 0, int(size * 0.4), int(size * 0.25))
    mouth.center = (r, int(size * 0.66))
    if face == "happy":
        pygame.draw.arc(s, (20, 20, 30), mouth, math.pi, 2 * math.pi, 3)
    elif face == "angry":
        pygame.draw.arc(s, (20, 20, 30), mouth.move(0, mouth.h // 2), 0, math.pi, 3)
    else:
        pygame.draw.circle(s, (20, 20, 30), mouth.center, max(3, size // 12))
    return s


# === 音效（用程式合成，不需要音檔）===

_audio_ok = None


def audio_ok() -> bool:
    global _audio_ok
    if _audio_ok is None:
        try:
            pygame.mixer.pre_init(44100, -16, 1, 256)
            pygame.mixer.init()
            _audio_ok = True
        except pygame.error:
            print("🔇 沒有音效裝置，靜音遊玩")
            _audio_ok = False
    return _audio_ok


def synth(kind: str, volume: float = 0.5):
    """合成簡單音效：jump / hit / coin / kick / hat / snare / perfect / miss"""
    if not audio_ok():
        return None
    import numpy as np
    sr = 44100

    def env(n, decay):
        return np.exp(-np.linspace(0, decay, n))

    if kind == "jump":
        n = int(sr * 0.15); t = np.arange(n) / sr
        wave = np.sign(np.sin(2 * np.pi * (300 + 900 * t / t[-1]) * t)) * env(n, 4)
    elif kind == "hit":
        n = int(sr * 0.4)
        wave = np.random.uniform(-1, 1, n) * env(n, 8)
    elif kind in ("coin", "perfect"):
        n = int(sr * 0.12); t = np.arange(n) / sr
        f = np.where(t < 0.05, 988, 1319) if kind == "coin" else np.where(t < 0.04, 1319, 1760)
        wave = np.sign(np.sin(2 * np.pi * f * t)) * env(n, 3)
    elif kind == "kick":
        n = int(sr * 0.25); t = np.arange(n) / sr
        wave = np.sin(2 * np.pi * (150 * np.exp(-t * 25) + 45) * t) * env(n, 6)
    elif kind == "snare":
        n = int(sr * 0.18); t = np.arange(n) / sr
        wave = (np.random.uniform(-1, 1, n) * 0.7 + np.sin(2 * np.pi * 190 * t) * 0.3) * env(n, 9)
    elif kind == "hat":
        n = int(sr * 0.05)
        wave = np.random.uniform(-1, 1, n) * env(n, 12)
    elif kind == "miss":
        n = int(sr * 0.2); t = np.arange(n) / sr
        wave = np.sign(np.sin(2 * np.pi * (220 - 120 * t / t[-1]) * t)) * env(n, 3)
    else:
        raise ValueError(kind)
    data = (wave * volume * 32767).astype(np.int16)
    channels = pygame.mixer.get_init()[2]
    if channels > 1:
        data = np.repeat(data.reshape(-1, 1), channels, axis=1)
    return pygame.sndarray.make_sound(np.ascontiguousarray(data))


def play(sound):
    if sound:
        sound.play()


# === 最高分紀錄 ===

def load_best(game: str) -> int:
    try:
        return json.loads(SCORE_FILE.read_text(encoding="utf-8")).get(game, 0)
    except (OSError, ValueError):
        return 0


def save_best(game: str, score: int) -> bool:
    """分數破紀錄時存檔並回傳 True"""
    try:
        data = json.loads(SCORE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if score <= data.get(game, 0):
        return False
    data[game] = score
    SCORE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCORE_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return True


def format_time(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"
