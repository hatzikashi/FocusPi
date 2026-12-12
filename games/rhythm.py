"""
games/rhythm.py — 梗圖節拍（兩軌節奏遊戲）

    按鈕 A：左軌      按鈕 B：右軌
    梗圖掉到判定線時剛好按下，兩軌同時掉下來就一起按

換成自己的梗圖（放在 assets/memes/）：
    note_a.png / note_a1.png…   左軌掉下來的梗圖
    note_b.png / note_b1.png…   右軌掉下來的梗圖
    dancer.png / dancer1.png…   旁邊跟著節拍跳舞的梗圖
    miss.png                    沒接到時跳出來的梗圖

自己的歌（選用）：放 assets/audio/game_song.ogg（或 .mp3 / .wav），並在 .env 設定
    GAME_SONG_BPM=120          歌的 BPM
    GAME_SONG_OFFSET_MS=0      第一拍在歌曲開始後幾毫秒
沒放歌的話，會用程式合成的鼓聲。
"""

import math
import os
import random

import pygame

from games import common as c

HIT_Y = 390
LANE_X = (c.WIDTH * 0.40, c.WIDTH * 0.60)
LANE_W = 130
NOTE_SIZE = 78
FALL_SPEED = 430                      # px/s
LEAD_IN = 2.0                         # 開始前倒數秒數
WINDOWS = (("PERFECT", 0.055, 300, c.YELLOW), ("GREAT", 0.10, 200, c.CYAN), ("GOOD", 0.15, 100, c.GREEN))
MISS_WINDOW = WINDOWS[-1][1]
SONG_BEATS = 112                      # 合成鼓聲版長度（120 BPM 約 56 秒）


class Rhythm:
    name = "梗圖節拍"
    key = "rhythm"

    def __init__(self):
        self.notes_img = (
            c.load_meme_set("note_a", NOTE_SIZE, [c.PINK, c.YELLOW], ("happy", "surprised")),
            c.load_meme_set("note_b", NOTE_SIZE, [c.CYAN, c.GREEN], ("surprised", "happy")),
        )
        self.dancers = c.load_meme_set("dancer", 150, [c.PINK], ("happy",))
        self.miss_img = c.load_meme("miss", 150, c.RED, "dead")
        self.snd = {k: c.synth(k, v) for k, v in
                    (("kick", 0.6), ("snare", 0.35), ("hat", 0.15), ("perfect", 0.18), ("miss", 0.2))}
        self.song = next((p for p in (c.AUDIO_DIR / f"game_song{e}" for e in (".ogg", ".mp3", ".wav")) if p.exists()), None)
        self.bpm = float(os.getenv("GAME_SONG_BPM", 120)) if self.song else 120.0
        self.offset = float(os.getenv("GAME_SONG_OFFSET_MS", 0)) / 1000 if self.song else 0.0
        self.best = c.load_best(self.key)
        self.reset()

    # --- 譜面 ---

    def _make_chart(self):
        beat = 60 / self.bpm
        total_beats = SONG_BEATS
        if self.song:
            try:
                total_beats = int((pygame.mixer.Sound(str(self.song)).get_length() - self.offset) / beat) - 4
            except pygame.error:
                pass
        notes = []
        last_lane = 0
        for i in range(4, total_beats):
            progress = i / total_beats
            t = self.offset + i * beat
            # 段落：前段四分音符、中段加八分音符、後段加雙押
            if i % 16 in (14, 15) and progress < 0.3:
                continue
            lane = last_lane if random.random() < 0.35 else 1 - last_lane
            notes.append({"t": t, "lane": lane})
            last_lane = lane
            if progress > 0.6 and i % 4 == 0 and random.random() < 0.5:
                notes.append({"t": t, "lane": 1 - lane})
            if progress > 0.3 and random.random() < 0.15 + 0.35 * progress:
                notes.append({"t": t + beat / 2, "lane": random.randint(0, 1)})
        for n in notes:
            n["img"] = random.choice(self.notes_img[n["lane"]])
            n["done"] = False
        return notes, self.offset + total_beats * beat + 1.5

    def reset(self):
        self.state = "ready"          # ready / playing / result
        self.notes, self.end_t = self._make_chart()
        self.start = None
        self.score = self.combo = self.max_combo = 0
        self.counts = {"PERFECT": 0, "GREAT": 0, "GOOD": 0, "MISS": 0}
        self.judgements = []          # [text, color, lane, age]
        self.particles = []           # [x, y, vx, vy, age, color]
        self.lane_flash = [0.0, 0.0]
        self.miss_flash = 0.0
        self.next_drum = 0
        self.new_record = False

    def _song_time(self, now):
        return now - self.start - LEAD_IN

    # --- 更新 ---

    def update(self, dt, now, btn):
        if self.state == "ready":
            if btn.pressed_a:
                self.state = "playing"
                self.start = now
                self._music_started = False
            elif btn.pressed_b:
                return "menu"
            return None
        if self.state == "result":
            if btn.pressed_a:
                self.reset()
            elif btn.pressed_b:
                return "menu"
            return None

        t = self._song_time(now)
        if self.song and not self._music_started and t >= 0:
            try:
                pygame.mixer.music.load(str(self.song))
                pygame.mixer.music.play()
            except pygame.error:
                self.song = None
            self._music_started = True
        if not self.song:
            self._play_drums(t)

        for lane, pressed in enumerate((btn.pressed_a, btn.pressed_b)):
            if pressed:
                self.lane_flash[lane] = 0.15
                self._hit(lane, t)

        for n in self.notes:
            if not n["done"] and t - n["t"] > MISS_WINDOW:
                n["done"] = True
                self._judge("MISS", n["lane"])

        self.lane_flash = [max(0.0, f - dt) for f in self.lane_flash]
        self.miss_flash = max(0.0, self.miss_flash - dt)
        for j in self.judgements:
            j[3] += dt
        self.judgements = [j for j in self.judgements if j[3] < 0.6]
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 900 * dt
            p[4] += dt
        self.particles = [p for p in self.particles if p[4] < 0.6]

        if t > self.end_t:
            self._finish()
        return None

    def _play_drums(self, t):
        """合成鼓聲：每拍大鼓、反拍小鼓、八分音符踩鈸"""
        half = 30 / self.bpm
        while self.next_drum * half <= t:
            i = self.next_drum
            if i % 2 == 0:
                c.play(self.snd["kick"] if (i // 2) % 2 == 0 else self.snd["snare"])
            c.play(self.snd["hat"])
            self.next_drum += 1

    def _hit(self, lane, t):
        candidates = [n for n in self.notes if not n["done"] and n["lane"] == lane and abs(n["t"] - t) <= MISS_WINDOW]
        if not candidates:
            return
        note = min(candidates, key=lambda n: abs(n["t"] - t))
        note["done"] = True
        diff = abs(note["t"] - t)
        for name, window, _, _ in WINDOWS:
            if diff <= window:
                self._judge(name, lane)
                break

    def _judge(self, name, lane):
        self.counts[name] += 1
        if name == "MISS":
            self.combo = 0
            self.miss_flash = 0.4
            c.play(self.snd["miss"])
            self.judgements.append(["MISS", c.RED, lane, 0.0])
            return
        points, color = next((p, col) for n, _, p, col in WINDOWS if n == name)
        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        self.score += int(points * (1 + min(self.combo, 50) / 25))
        self.judgements.append([name, color, lane, 0.0])
        if name == "PERFECT":
            c.play(self.snd["perfect"])
        for _ in range(14 if name == "PERFECT" else 8):
            ang = random.uniform(math.pi * 1.1, math.pi * 1.9)
            spd = random.uniform(200, 480)
            self.particles.append([LANE_X[lane], HIT_Y, math.cos(ang) * spd, math.sin(ang) * spd, 0.0, color])

    def _finish(self):
        self.state = "result"
        pygame.mixer.music.stop() if c.audio_ok() else None
        self.new_record = c.save_best(self.key, self.score)
        self.best = max(self.best, self.score)

    def _accuracy(self):
        total = sum(self.counts.values())
        if not total:
            return 0.0
        return (self.counts["PERFECT"] + self.counts["GREAT"] * 0.7 + self.counts["GOOD"] * 0.4) / total

    def _grade(self):
        acc = self._accuracy()
        return next(g for g, th in (("S", 0.92), ("A", 0.8), ("B", 0.65), ("C", 0.45), ("D", 0)) if acc >= th)

    def stop(self):
        if c.audio_ok():
            pygame.mixer.music.stop()

    # --- 繪圖 ---

    def draw(self, screen, now):
        screen.fill(c.BG)
        t = self._song_time(now) if self.start is not None else -LEAD_IN
        beat_phase = ((t - self.offset) * self.bpm / 60) % 1 if t >= 0 else 0.0
        pulse = (1 - beat_phase) ** 3 if self.state == "playing" else 0.0

        # 背景光束隨節拍閃
        for i in range(10):
            ang = i / 10 * math.tau + now * 0.2
            color = (40 + int(40 * pulse), 30, 80 + int(50 * pulse))
            end = (c.WIDTH / 2 + math.cos(ang) * 900, c.HEIGHT / 2 + math.sin(ang) * 900)
            end2 = (c.WIDTH / 2 + math.cos(ang + 0.18) * 900, c.HEIGHT / 2 + math.sin(ang + 0.18) * 900)
            pygame.draw.polygon(screen, color, [(c.WIDTH / 2, c.HEIGHT / 2), end, end2])

        # 軌道
        for lane, x in enumerate(LANE_X):
            rect = pygame.Rect(0, 0, LANE_W, c.HEIGHT)
            rect.centerx = int(x)
            lane_surf = pygame.Surface(rect.size, pygame.SRCALPHA)
            glow = 60 + int(150 * self.lane_flash[lane] / 0.15)
            lane_surf.fill((*(c.PINK if lane == 0 else c.CYAN), glow // 3))
            screen.blit(lane_surf, rect)
            ring_r = NOTE_SIZE // 2 + 6 + int(5 * pulse)
            pygame.draw.circle(screen, c.PINK if lane == 0 else c.CYAN, (int(x), HIT_Y), ring_r, 5)
            c.draw_text(screen, "A" if lane == 0 else "B", 22, c.INK, center=(x, HIT_Y + ring_r + 22))

        # 掉落的梗圖
        if self.state == "playing":
            for n in self.notes:
                if n["done"]:
                    continue
                y = HIT_Y - (n["t"] - t) * FALL_SPEED
                if y < -NOTE_SIZE:
                    continue
                img = n["img"]
                screen.blit(img, img.get_rect(center=(LANE_X[n["lane"]], y)))

        for x, y, _, _, age, color in self.particles:
            pygame.draw.circle(screen, color, (int(x), int(y)), max(1, int(6 * (1 - age / 0.6))))
        for text, color, lane, age in self.judgements:
            size = int(30 + 10 * max(0.0, 0.15 - age) / 0.15)
            c.draw_text(screen, text, size, color, center=(LANE_X[lane], HIT_Y - 90 - age * 60))

        # 旁邊跳舞的梗圖（跟著拍子彈；MISS 時換成 miss 梗圖）
        if self.miss_flash > 0:
            dancer = self.miss_img
        else:
            beat_idx = int((t - self.offset) * self.bpm / 60) if t >= 0 else 0
            dancer = self.dancers[beat_idx % len(self.dancers)]
            if len(self.dancers) == 1 and beat_idx % 2:
                dancer = pygame.transform.flip(dancer, True, False)
        scale = 1 + 0.12 * pulse
        d = pygame.transform.smoothscale(dancer, (int(dancer.get_width() * scale), int(dancer.get_height() * scale)))
        screen.blit(d, d.get_rect(midbottom=(115, HIT_Y + 40)))
        tilt = pygame.transform.rotate(d, 8 * math.sin(now * 6))
        screen.blit(tilt, tilt.get_rect(midbottom=(c.WIDTH - 115, HIT_Y + 40)))

        # 分數與連擊
        c.draw_text(screen, f"{self.score:07d}", 28, c.INK, topleft=(16, 14))
        c.draw_text(screen, f"最高 {self.best:07d}", 16, c.MUTED, topleft=(16, 48), shadow=False)
        if self.combo >= 3:
            c.draw_text(screen, f"{self.combo} COMBO", 34 + int(6 * pulse), c.YELLOW, center=(c.WIDTH / 2, 60))

        if self.state == "ready":
            veil = pygame.Surface((c.WIDTH, c.HEIGHT), pygame.SRCALPHA)
            veil.fill((10, 5, 25, 180))
            screen.blit(veil, (0, 0))
            c.draw_text(screen, "梗圖節拍", 64, c.CYAN, center=(c.WIDTH / 2, 150))
            c.draw_text(screen, "梗圖掉到圈圈時按下：A 左軌、B 右軌", 26, c.INK, center=(c.WIDTH / 2, 225))
            if (now * 2) % 2 < 1.3:
                c.draw_text(screen, "按 A 開始   ·   B 回選單", 24, c.YELLOW, center=(c.WIDTH / 2, 280))
        elif self.state == "playing" and t < 0:
            c.draw_text(screen, str(int(-t) + 1), 96, c.YELLOW, center=(c.WIDTH / 2, c.HEIGHT / 2 - 30))
        elif self.state == "result":
            veil = pygame.Surface((c.WIDTH, c.HEIGHT), pygame.SRCALPHA)
            veil.fill((10, 5, 25, 200))
            screen.blit(veil, (0, 0))
            grade = self._grade()
            grade_color = {"S": c.YELLOW, "A": c.PINK, "B": c.CYAN, "C": c.GREEN}.get(grade, c.MUTED)
            c.draw_text(screen, grade, 120, grade_color, center=(c.WIDTH / 2 - 170, 190))
            c.draw_text(screen, f"{self.score} 分", 44, c.INK, topleft=(c.WIDTH / 2 - 60, 100))
            lines = [f"PERFECT {self.counts['PERFECT']}", f"GREAT {self.counts['GREAT']}",
                     f"GOOD {self.counts['GOOD']}   MISS {self.counts['MISS']}",
                     f"最大連擊 {self.max_combo}・準確率 {self._accuracy():.0%}"]
            for i, line in enumerate(lines):
                c.draw_text(screen, line, 22, c.INK, topleft=(c.WIDTH / 2 - 60, 160 + i * 32), shadow=False)
            if self.new_record:
                c.draw_text(screen, "★ 新紀錄！", 28, c.YELLOW, center=(c.WIDTH / 2, 330))
            c.draw_text(screen, "A 再玩一次   ·   B 回選單", 24, c.MUTED, center=(c.WIDTH / 2, 400))
