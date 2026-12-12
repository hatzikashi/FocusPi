"""
games/runner.py — 梗圖跳跳（無限跑酷）

    按鈕 A：跳（按越久跳越高）
    按鈕 B：蹲下（閃過飛過來的梗圖；在空中按會快速落地）

換成自己的梗圖（放在 assets/memes/，png/jpg 都可以）：
    player.png 或 player1.png、player2.png…   主角（多張會輪流當跑步動畫）
    obstacle1.png、obstacle2.png…             地上的障礙物
    flying1.png、flying2.png…                 飛過來的障礙物（要蹲下閃）
    gameover.png                              撞到時跳出來的梗圖
"""

import math
import random

import pygame

from games import common as c

GROUND_Y = 410
PLAYER_X = 110
PLAYER_H = 76
GRAVITY = 2800
JUMP_V = -980
START_SPEED = 380
MAX_SPEED = 950

MILESTONE_LINES = [
    "這速度比我讀書快多了", "專注力 +1", "教授：你在幹嘛", "再跑一下就回去讀書",
    "我的腳比我的成績還強", "休息是為了走更長遠的路", "番茄鐘：你給我回來", "跳過障礙，跳過期末",
]


class Runner:
    name = "梗圖跳跳"
    key = "runner"

    def __init__(self):
        self.player_frames = c.load_meme_set("player", PLAYER_H, [c.PINK], ("happy",))
        self.player_dead = c.load_meme("player_dead", PLAYER_H, c.PINK, "dead")
        self.ground_imgs = c.load_meme_set("obstacle", 64, [c.CYAN, c.GREEN, c.YELLOW], ("angry", "surprised"))
        self.flying_imgs = c.load_meme_set("flying", 52, [c.YELLOW, c.RED], ("surprised", "angry"))
        self.gameover_img = c.load_meme("gameover", 170, c.RED, "dead")
        self.snd_jump, self.snd_hit, self.snd_coin = c.synth("jump", 0.25), c.synth("hit", 0.4), c.synth("coin", 0.3)
        self.best = c.load_best(self.key)
        self.stars = [(random.randrange(c.WIDTH), random.randrange(GROUND_Y - 40), random.random()) for _ in range(60)]
        self.reset()

    def reset(self):
        self.state = "ready"             # ready / playing / dead
        self.y = GROUND_Y - PLAYER_H
        self.vy = 0.0
        self.ducking = False
        self.speed = START_SPEED
        self.distance = 0.0
        self.obstacles = []
        self.next_spawn = 1.0
        self.scroll = 0.0
        self.run_t = 0.0
        self.popups = []                 # [text, x, y, age]
        self.next_milestone = 500
        self.new_record = False
        self.shake = 0.0

    @property
    def score(self):
        return int(self.distance / 10)

    # --- 更新 ---

    def update(self, dt, now, btn):
        if self.state == "ready":
            if btn.pressed_a:
                self.state = "playing"
                self._jump()
            elif btn.pressed_b:
                return "menu"
            return None

        if self.state == "dead":
            self.shake = max(0.0, self.shake - dt)
            if btn.pressed_a:
                self.reset()
                self.state = "playing"
            elif btn.pressed_b:
                return "menu"
            return None

        # 主角
        on_ground = self.y >= GROUND_Y - self._player_h() - 0.5
        if btn.pressed_a and on_ground:
            self._jump()
        if not btn.held_a and self.vy < -300:
            self.vy *= 0.6               # 提早放開 → 跳比較低
        self.ducking = btn.held_b
        g = GRAVITY * (3 if self.ducking and not on_ground else 1)
        self.vy += g * dt
        self.y += self.vy * dt
        floor = GROUND_Y - self._player_h()
        if self.y >= floor:
            self.y, self.vy = floor, 0.0

        # 世界
        self.speed = min(MAX_SPEED, self.speed + 14 * dt)
        self.distance += self.speed * dt
        self.scroll += self.speed * dt
        self.run_t += dt * self.speed / 60

        self.next_spawn -= dt
        if self.next_spawn <= 0:
            self._spawn()
        for ob in self.obstacles:
            ob["x"] -= self.speed * dt
            if ob["kind"] == "fly":
                ob["phase"] += dt * 6
        self.obstacles = [ob for ob in self.obstacles if ob["x"] + ob["img"].get_width() > -10]

        # 碰撞（判定框縮小一點，比較不會覺得冤枉）
        hit_player = self._player_rect().inflate(-PLAYER_H * 0.3, -PLAYER_H * 0.25)
        for ob in self.obstacles:
            if hit_player.colliderect(self._ob_rect(ob).inflate(-ob["img"].get_width() * 0.3, -ob["img"].get_height() * 0.3)):
                self._die()
                break

        # 里程碑彈幕
        if self.score >= self.next_milestone:
            c.play(self.snd_coin)
            self.popups.append([random.choice(MILESTONE_LINES), c.WIDTH + 10, random.randint(70, 200), 0.0])
            self.next_milestone += 500
        for p in self.popups:
            p[1] -= 220 * dt
            p[3] += dt
        self.popups = [p for p in self.popups if p[1] > -500]
        return None

    def _player_h(self):
        return int(PLAYER_H * 0.6) if self.ducking else PLAYER_H

    def _player_rect(self):
        img = self.player_frames[0]
        return pygame.Rect(PLAYER_X, self.y, img.get_width(), self._player_h())

    def _ob_rect(self, ob):
        img = ob["img"]
        y = ob["y"] + (math.sin(ob["phase"]) * 6 if ob["kind"] == "fly" else 0)
        return pygame.Rect(ob["x"], y, img.get_width(), img.get_height())

    def _jump(self):
        self.vy = JUMP_V
        c.play(self.snd_jump)

    def _spawn(self):
        fly = self.score > 300 and random.random() < 0.3
        if fly:
            img = random.choice(self.flying_imgs)
            # 高度剛好：站著會撞到、蹲下可以過
            y = GROUND_Y - PLAYER_H * 0.6 - img.get_height() - 4
            self.obstacles.append({"kind": "fly", "img": img, "x": c.WIDTH + 20, "y": y, "phase": 0.0})
        else:
            count = 2 if self.score > 600 and random.random() < 0.25 else 1
            for i in range(count):
                img = random.choice(self.ground_imgs)
                scale = random.uniform(0.8, 1.15)
                img = pygame.transform.smoothscale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
                self.obstacles.append({"kind": "ground", "img": img, "x": c.WIDTH + 20 + i * img.get_width() * 0.9,
                                       "y": GROUND_Y - img.get_height(), "phase": 0.0})
        # 速度越快，間隔時間越短，但保持可以反應的距離
        self.next_spawn = random.uniform(0.75, 1.6) * (START_SPEED / self.speed) ** 0.5

    def _die(self):
        self.state = "dead"
        self.shake = 0.35
        c.play(self.snd_hit)
        self.new_record = c.save_best(self.key, self.score)
        self.best = max(self.best, self.score)

    # --- 繪圖 ---

    def draw(self, screen, now):
        ox = random.randint(-6, 6) if self.shake > 0 else 0
        oy = random.randint(-6, 6) if self.shake > 0 else 0
        world = pygame.Surface((c.WIDTH, c.HEIGHT))
        self._draw_background(world, now)

        for ob in self.obstacles:
            world.blit(ob["img"], self._ob_rect(ob))

        # 主角：跑步時上下彈跳、多張圖輪播；蹲下時壓扁
        if self.state == "dead":
            img = self.player_dead
        else:
            img = self.player_frames[int(self.run_t * 0.15) % len(self.player_frames)]
        if self.ducking:
            img = pygame.transform.smoothscale(img, (int(img.get_width() * 1.2), self._player_h()))
        bob = 0
        on_ground = self.y >= GROUND_Y - self._player_h() - 0.5
        if self.state == "playing" and on_ground:
            bob = -abs(math.sin(self.run_t * 0.5)) * 6
        elif self.state == "playing":
            img = pygame.transform.rotate(img, max(-20, min(20, -self.vy / 40)))
        shadow_w = max(20, img.get_width() - int((GROUND_Y - self.y - self._player_h()) / 4))
        pygame.draw.ellipse(world, (12, 10, 30), (PLAYER_X + (img.get_width() - shadow_w) / 2, GROUND_Y - 6, shadow_w, 12))
        world.blit(img, (PLAYER_X, self.y + bob))

        for text, x, y, _ in self.popups:
            c.draw_text(world, text, 26, c.YELLOW, topleft=(x, y))

        c.draw_text(world, f"{self.score:05d}", 30, c.INK, topleft=(c.WIDTH - 140, 16))
        c.draw_text(world, f"最高 {self.best:05d}", 18, c.MUTED, topleft=(c.WIDTH - 140, 52), shadow=False)

        if self.state == "ready":
            c.draw_text(world, "梗圖跳跳", 64, c.PINK, center=(c.WIDTH / 2, 150))
            c.draw_text(world, "A 跳（按久跳高）   B 蹲下", 26, c.INK, center=(c.WIDTH / 2, 225))
            blink = (now * 2) % 2 < 1.3
            if blink:
                c.draw_text(world, "按 A 開始   ·   B 回選單", 24, c.YELLOW, center=(c.WIDTH / 2, 275))
        elif self.state == "dead":
            veil = pygame.Surface((c.WIDTH, c.HEIGHT), pygame.SRCALPHA)
            veil.fill((10, 5, 25, 170))
            world.blit(veil, (0, 0))
            pop = min(1.0, (0.35 - self.shake) / 0.2 + 0.4) if self.shake > 0 else 1.0
            go = self.gameover_img
            if pop < 1:
                go = pygame.transform.smoothscale(go, (max(1, int(go.get_width() * pop)), max(1, int(go.get_height() * pop))))
            world.blit(go, go.get_rect(center=(c.WIDTH / 2, 150)))
            c.draw_text(world, f"{self.score} 分", 48, c.INK, center=(c.WIDTH / 2, 280))
            if self.new_record:
                c.draw_text(world, "★ 新紀錄！", 30, c.YELLOW, center=(c.WIDTH / 2, 330))
            c.draw_text(world, "A 再玩一次   ·   B 回選單", 24, c.MUTED, center=(c.WIDTH / 2, 390))

        screen.blit(world, (ox, oy))

    def _draw_background(self, s, now):
        s.fill(c.BG)
        for x, y, depth in self.stars:
            sx = (x - self.scroll * 0.05 * depth) % c.WIDTH
            r = 1 if depth < 0.6 else 2
            pygame.draw.circle(s, (90 + int(120 * depth),) * 3, (int(sx), y), r)
        # 兩層山丘（視差）
        for layer, (color, speed, amp, base) in enumerate([((48, 38, 96), 0.15, 50, 330), ((70, 52, 130), 0.35, 35, 370)]):
            pts = [(0, GROUND_Y)]
            for x in range(0, c.WIDTH + 41, 40):
                wx = x + self.scroll * speed
                pts.append((x, base - amp * (0.5 + 0.5 * math.sin(wx / (140 + layer * 60)))))
            pts.append((c.WIDTH, GROUND_Y))
            pygame.draw.polygon(s, color, pts)
        # 地面
        pygame.draw.rect(s, (36, 28, 72), (0, GROUND_Y, c.WIDTH, c.HEIGHT - GROUND_Y))
        pygame.draw.line(s, c.CYAN, (0, GROUND_Y), (c.WIDTH, GROUND_Y), 3)
        for i in range(-1, c.WIDTH // 60 + 2):
            x = i * 60 - self.scroll % 60
            pygame.draw.line(s, (60, 50, 110), (x, GROUND_Y + 14), (x + 24, GROUND_Y + 14), 3)
            pygame.draw.line(s, (60, 50, 110), (x + 30, GROUND_Y + 40), (x + 44, GROUND_Y + 40), 3)
