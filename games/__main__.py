"""
FocusPi 遊戲機（休息時間玩）

    python -m games                   開選單（視窗模式）
    python -m games --fullscreen      樹莓派觸控螢幕全螢幕
    python -m games --limit 300       最多玩 300 秒，時間到就回去讀書
    python -m games --game runner     直接進某個遊戲（runner / rhythm）

main.py 在休息時間可以這樣呼叫：
    from games.__main__ import run
    run(limit_sec=break_sec, fullscreen=True)

選單：A 切換遊戲、B 開始；遊戲中兩顆按鈕同時長按 1.5 秒（或 Esc）回選單。
"""

import argparse
import math
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from games import common as c
from games.rhythm import Rhythm
from games.runner import Runner

GAMES = (Runner, Rhythm)
DESCRIPTIONS = {Runner: "A 跳、B 蹲，閃過梗圖障礙", Rhythm: "跟著節拍，A／B 接住掉下來的梗圖"}


def run(limit_sec=None, fullscreen=False, start_game=None, max_frames=None):
    """開啟遊戲機；limit_sec 時間到會顯示提醒後結束。max_frames 只給自動測試用。"""
    c.audio_ok()
    pygame.init()
    c._font_cache.clear()          # 重複呼叫 run() 時，舊字型物件已失效
    flags = pygame.FULLSCREEN | pygame.SCALED if fullscreen else pygame.SCALED
    screen = pygame.display.set_mode((c.WIDTH, c.HEIGHT), flags)
    pygame.display.set_caption("FocusPi 遊戲機")
    # 關掉文字輸入，避免中文輸入法（注音）攔截空白鍵和 Enter
    pygame.key.stop_text_input()
    # 把視窗拉到最前面並取得鍵盤焦點
    try:
        window = pygame.Window.from_display_module()
        window.focus()
    except (AttributeError, pygame.error):
        pass
    if fullscreen:
        pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()
    buttons = c.Buttons()

    previews = [c.load_meme_set("player", 120, [c.PINK], ("happy",))[0],
                c.load_meme_set("dancer", 120, [c.CYAN], ("surprised",))[0]]
    selected = 0
    current = None
    begin = time.perf_counter()
    times_up_at = None
    frames = 0

    if start_game:
        current = next(g for g in GAMES if g.key == start_game)()

    running = True
    while running:
        dt = min(clock.tick(c.FPS) / 1000, 0.05)
        now = time.perf_counter()
        events = pygame.event.get()
        if any(e.type == pygame.QUIT for e in events):
            break
        buttons.update(events, now)

        remaining = None if limit_sec is None else limit_sec - (now - begin)
        if remaining is not None and remaining <= 0 and times_up_at is None:
            times_up_at = now
            if current and hasattr(current, "stop"):
                current.stop()

        if times_up_at is not None:
            _draw_times_up(screen, now - times_up_at)
            if now - times_up_at > 4 or (now - times_up_at > 1 and (buttons.pressed_a or buttons.pressed_b)):
                running = False
        elif current is None:
            if buttons.exit_requested:
                break
            direct = _direct_pick(events)
            if direct is not None:
                selected = direct
                current = GAMES[selected]()
                buttons.pressed_a = buttons.pressed_b = False
            elif buttons.pressed_a:
                selected = (selected + 1) % len(GAMES)
            elif buttons.pressed_b:
                current = GAMES[selected]()
            if current is None:
                _draw_menu(screen, now, selected, previews, remaining)
        else:
            result = current.update(dt, now, buttons)
            if result == "menu" or buttons.exit_requested:
                if hasattr(current, "stop"):
                    current.stop()
                current = None
                selected = (selected + 1) % len(GAMES)   # 回選單時自動停在另一款
                continue
            current.draw(screen, now)
            if remaining is not None:
                color = c.RED if remaining < 30 else c.MUTED
                c.draw_text(screen, f"休息剩 {c.format_time(remaining)}", 18, color,
                            center=(c.WIDTH / 2, c.HEIGHT - 16), shadow=False)

        pygame.display.flip()
        frames += 1
        if max_frames and frames >= max_frames:
            break

    buttons.close()
    pygame.quit()


def _card_rect(i):
    card = pygame.Rect(0, 0, 290, 270)
    card.center = (c.WIDTH / 2 + (i - 0.5) * 330, 270)
    return card


def _direct_pick(events):
    """鍵盤 1、2 或直接點卡片 → 回傳遊戲編號"""
    for e in events:
        if e.type == pygame.KEYDOWN and pygame.K_1 <= e.key < pygame.K_1 + len(GAMES):
            return e.key - pygame.K_1
        if e.type == pygame.MOUSEBUTTONDOWN:
            for i in range(len(GAMES)):
                if _card_rect(i).collidepoint(e.pos):
                    return i
    return None


def _draw_menu(screen, now, selected, previews, remaining):
    screen.fill(c.BG)
    for i in range(40):
        x = (i * 97 + now * 20 * (1 + i % 3)) % c.WIDTH
        y = (i * 53) % c.HEIGHT
        pygame.draw.circle(screen, (70, 60, 120), (int(x), y), 1 + i % 2)
    c.draw_text(screen, "FocusPi 遊戲機", 46, c.INK, center=(c.WIDTH / 2, 60))
    if remaining is not None:
        c.draw_text(screen, f"休息時間還剩 {c.format_time(remaining)}", 20, c.YELLOW,
                    center=(c.WIDTH / 2, 102), shadow=False)

    for i, game in enumerate(GAMES):
        cx = c.WIDTH / 2 + (i - 0.5) * 330
        is_sel = i == selected
        card = pygame.Rect(0, 0, 290, 270)
        card.center = (cx, 270 - (8 * math.sin(now * 4) if is_sel else 0))
        pygame.draw.rect(screen, (48, 40, 92) if is_sel else (34, 29, 66), card, border_radius=22)
        if is_sel:
            pygame.draw.rect(screen, c.PINK if i == 0 else c.CYAN, card, 4, border_radius=22)
        img = previews[i]
        screen.blit(img, img.get_rect(center=(cx, card.top + 95)))
        c.draw_text(screen, game.name, 30, c.INK, center=(cx, card.top + 185))
        c.draw_text(screen, DESCRIPTIONS[game], 16, c.MUTED, center=(cx, card.top + 222), shadow=False)
        c.draw_text(screen, f"最高 {c.load_best(game.key)}", 16, c.YELLOW, center=(cx, card.top + 248), shadow=False)
        badge_color = (c.PINK if i == 0 else c.CYAN) if is_sel else (70, 62, 120)
        pygame.draw.circle(screen, badge_color, (card.left + 26, card.top + 26), 17)
        c.draw_text(screen, str(i + 1), 20, c.BG if is_sel else c.INK, center=(card.left + 26, card.top + 26), shadow=False)

    c.draw_text(screen, "空白鍵(A) 換遊戲   ·   Enter(B) 開始   ·   按 1 / 2 直接玩",
                20, c.INK, center=(c.WIDTH / 2, c.HEIGHT - 30))


def _draw_times_up(screen, elapsed):
    screen.fill(c.BG)
    bounce = abs(math.sin(elapsed * 5)) * 12
    c.draw_text(screen, "休息結束！", 64, c.YELLOW, center=(c.WIDTH / 2, 190 - bounce))
    c.draw_text(screen, "回去讀書囉，下一顆番茄鐘加油", 30, c.INK, center=(c.WIDTH / 2, 270))


def _cli():
    p = argparse.ArgumentParser(description="FocusPi 遊戲機")
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--limit", type=float, help="最多玩幾秒")
    p.add_argument("--game", choices=[g.key for g in GAMES])
    args = p.parse_args()
    run(limit_sec=args.limit, fullscreen=args.fullscreen, start_game=args.game)


if __name__ == "__main__":
    _cli()
