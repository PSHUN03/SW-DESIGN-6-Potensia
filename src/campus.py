"""취업 서바이벌: 화면 전환과 입력. 여기서 게임이 시작된다."""
import json
import math
import random
import sys
from functools import lru_cache
from pathlib import Path

import pygame as pg
from battle import Battle
from data import ACHIEVEMENTS, CERTS, COMBO, COMBOS, COURSES, MAX_LEVEL, MAX_PERK, MODES, OPTIONS, PASSIVES, WEAPONS, grade
from hiring import Hiring
from sound import Audio
from ui import CORAL, CREAM, DIM, GOLD, H, LINE, MINT, NAVY, PANEL, PANEL2, W, cell, font, panel, shade, sprite, text

# 최고 기록, 본 도움말, 업적, 도감, 설정. 제출 폴더에 파일이 섞이지 않도록 사용자 폴더(홈 폴더)에 저장한다
RECORD = Path.home() / "Potensia_최고기록.json"
MARGIN = 24  # 홈 화면 왼쪽·오른쪽 여백
CHEST_OPEN, REEL_STOP = .5, 1.3  # 상자가 열리는 때, 첫 칸이 멈추는 때(초)
GACHA_TIME, GACHA_STEPS = 1.3, 18  # 덤 부가 요소 뽑기가 도는 시간(초), 지나가는 칸 수


@lru_cache(None)
def glowing(icon):
    """조합 무기 아이콘: 금빛 테두리를 두른다."""
    base = cell("weapons", icon, 60, 5)
    edge = pg.mask.from_surface(base).to_surface(setcolor=pg.Color(GOLD), unsetcolor=(0, 0, 0, 0))
    out = pg.Surface((68, 68), pg.SRCALPHA)
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)):
        out.blit(edge, (4 + dx, 4 + dy))
    out.blit(base, (4, 4))
    return out


def partner(w):
    """w와 합쳐지는 무기와 조합 이름."""
    return next(((b if w == a else a, name) for name, a, b, *_ in COMBOS if w in (a, b)), (None, None))


def wrap(value, width, bold=False):
    """카드 폭에 맞춰 띄어쓰기에서 줄을 나눈다."""
    lines = [""]
    for word in value.split(" "):
        test = f"{lines[-1]} {word}".strip()
        if lines[-1] and font(12, bold).size(test)[0] > width:
            lines.append(word)
        else:
            lines[-1] = test
    return lines


def stars(rank, top):
    return "★" * rank + "☆" * (top - rank)


@lru_cache(None)
def silhouette(icon):
    """도감에서 아직 못 본 무기: 검은 실루엣."""
    return pg.mask.from_surface(icon).to_surface(setcolor=(52, 62, 88), unsetcolor=(0, 0, 0, 0))


class Game:
    def __init__(self):
        if sys.platform == "win32":  # 작업 표시줄에 파이썬 대신 게임 아이콘(마스코트)이 뜨게 한다
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Potensia.JobSurvival")
        pg.mixer.pre_init(22050, -16, 1, 512, allowedchanges=0)
        pg.init()
        pg.display.set_caption("취업 서바이벌 | Potensia")
        self.screen = pg.display.set_mode((W, H), pg.SCALED | pg.RESIZABLE)  # 그림을 쓰려면 창이 먼저 있어야 한다
        mascot = sprite("mascot")
        icon = pg.Surface((max(mascot.get_size()),) * 2, pg.SRCALPHA)  # 정사각형이어야 찌그러지지 않는다
        icon.blit(mascot, ((icon.get_width() - mascot.get_width()) // 2, (icon.get_height() - mascot.get_height()) // 2))
        pg.display.set_icon(icon)
        self.screen.fill(NAVY)
        self.screen.blit(sprite("logo"), (W // 2 - sprite("logo").get_width() // 2, 110))
        pg.display.flip()  # 소리를 만드는 동안 팀 로고를 보여 준다
        self.audio = Audio()
        self.auto, self.autolevel, self.battle, self.hiring = False, False, None, None
        self.mouse, self.mouse_moved, self.buttons, self.toasts = (0, 0), False, [], []
        self.score, self.new_best = 0, False
        self.wipe_ask, self.wiped = 0.0, 0.0  # 기록 지우기: 확인을 기다리는 남은 시간, 다 지웠다는 안내가 남은 시간(초)
        self.load_profile()
        self.audio.volume(self.options["sfx"], self.options["music"])
        self.state, self.back, self.age = "logo", "title", 0

    # ---------- 기록 파일 ----------
    def load_profile(self):
        try:
            data = json.loads(RECORD.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}  # 첫 실행이거나 파일이 깨졌으면 처음부터
        data = data if isinstance(data, dict) else {}
        get = lambda key, kind: data[key] if isinstance(data.get(key), kind) else kind()
        self.best = get("score", int)
        self.tips, self.done, self.seen = (set(get(key, list)) for key in ("tips", "done", "seen"))  # 본 도움말, 업적, 도감
        saved = get("options", dict)
        self.options = {key: saved[key] if saved.get(key) in values else values[0] for key, (_, values) in OPTIONS.items()}

    def save_profile(self):
        try:
            RECORD.write_text(json.dumps({"score": self.best, "tips": sorted(self.tips), "done": sorted(self.done),
                                          "seen": sorted(self.seen), "options": self.options}, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass  # 쓰기 금지 폴더에서도 게임은 계속된다

    # ---------- 업적 ----------
    def check(self):
        """업적 조건을 살핀다. 가벼워서 매 프레임 불러도 된다."""
        run = self.battle
        if not self.seen.issuperset(run.weapons):  # 도감: 한 번이라도 손에 넣은 무기
            self.seen |= set(run.weapons)
            self.save_profile()
        combos = sum(w >= COMBO for w in self.seen)
        for key, ok in (("grad", run.won), ("summa", run.won and run.gpa >= 4.5), ("hard", run.won and run.mode == 2),
                        ("nohit", run.course >= 2 and not sum(run.hurts[:2])), ("attend", all(run.attended)),
                        ("certs", all(map(run.licensed, range(len(CERTS))))), ("villain", run.villain_down), ("final", run.final_down),
                        ("kills", run.kills >= 1000), ("combo", combos), ("combos", combos == len(COMBOS))):
            if ok:
                self.unlock(key)

    def unlock(self, key):
        if key not in self.done:
            self.done.add(key)
            self.save_profile()
            self.toasts.append([ACHIEVEMENTS[key][0], 3.0])
            self.audio.cue("fanfare")

    def finish_run(self, company, extra=0):
        """한 판의 점수를 계산하고 최고 기록이면 파일에 남긴다. extra는 연봉 협상 보너스."""
        run = self.battle
        self.score = int(run.kills * 10 + run.gpa * 1000 + 400 * sum(map(run.licensed, range(5))) + 1500 * run.won
                         + (0 if company is None else (4000, 2500, 1500)[company // 6]) + extra) * (10 + 2 * run.mode) // 10
        self.new_best = self.score > self.best
        self.best = max(self.best, self.score)
        self.save_profile()  # 이번 판에 본 도움말도 함께 남긴다

    # ---------- 화면 전환 ----------
    def go(self, state):
        self.state, self.age, self.buttons = state, 0, []
        pg.mouse.set_visible(state != "play")

    def home(self):
        self.save_profile()  # 정지 화면에서 '처음으로'를 눌러도 이번 판에 본 도움말이 남게
        self.audio.music("title")
        self.go("title")

    def start(self, mode):
        self.battle = Battle(self.audio, mode, self.options, self.tips)
        self.audio.music("battle")
        self.go("play")

    def resume(self):
        self.go("play")

    def choose(self, n):
        # 사격하던 클릭이 카드를 잘못 고르지 않도록 잠깐 기다린다
        if self.age > .4 and n < len(self.cards):
            self.battle.take(self.cards[n])
            self.audio.cue("click")
            self.resume()

    def apply(self):
        self.hiring = Hiring(self)
        self.go("hire")

    def retry(self):
        self.start(self.battle.mode)

    def open(self, state):
        """설정, 업적·도감: 닫으면 연 화면으로 돌아간다."""
        self.back = self.state
        self.go(state)

    def close(self):
        self.go(self.back)

    def cycle(self, key):
        values = OPTIONS[key][1]
        self.options[key] = values[(values.index(self.options[key]) + 1) % len(values)]
        self.audio.volume(self.options["sfx"], self.options["music"])
        self.save_profile()

    def reset_tips(self):
        self.tips.clear()
        self.save_profile()

    def wipe(self):
        """최고 기록·업적·도감·도움말·설정을 모두 처음 상태로. 실수로 지우지 않게 3초 안에 한 번 더 눌러야 한다."""
        if self.wipe_ask <= 0:
            self.wipe_ask = 3.0
            return
        self.wipe_ask, self.wiped = 0.0, 2.5
        try:
            RECORD.unlink(missing_ok=True)
        except OSError:
            pass
        self.load_profile()  # 파일이 없으니 처음 켠 것과 같은 값이 된다
        self.score, self.new_best = 0, False
        self.audio.volume(self.options["sfx"], self.options["music"])
        self.audio.cue("hurt")

    # ---------- 버튼 ----------
    def hotspot(self, rect, action, key=None):
        self.buttons.append((pg.Rect(rect), action, key))

    def button(self, rect, label, action, key=None, chosen=False):
        rect = pg.Rect(rect)
        hover = rect.collidepoint(self.mouse)
        panel(self.screen, rect, "#2a8f78" if chosen else PANEL2 if hover else PANEL, CREAM if hover else MINT if chosen else LINE)
        text(self.screen, label, rect.centerx, rect.centery - 7, bold=chosen, align=.5)
        self.hotspot(rect, action, key)

    # ---------- 입력 ----------
    def event(self, e):
        if e.type == pg.QUIT:
            pg.quit()
            sys.exit()
        if e.type == pg.WINDOWFOCUSLOST and self.state == "play":
            self.go("pause")
        elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            for rect, action, _ in reversed(self.buttons):
                if rect.collidepoint(e.pos):
                    self.audio.cue("click")
                    action()
                    break
            else:
                if self.state == "logo":
                    self.home()
        elif e.type == pg.KEYDOWN:
            self.key(e.key)

    def key(self, key):
        if key == pg.K_F11:
            pg.display.toggle_fullscreen()
        elif key == pg.K_m:
            self.audio.toggle()
        elif self.state == "logo":
            self.home()
        elif key == pg.K_f and self.state == "play":
            self.auto = not self.auto
        elif key == pg.K_l and self.state in ("play", "cards"):  # 자동 레벨업: 카드 화면에서 누르면 바로 골라 준다
            self.autolevel = not self.autolevel
            self.battle.say("자동 레벨업 " + ("켜짐: 조합에 가까운 무기를 알아서 고른다" if self.autolevel else "꺼짐"), 1.5)
            if self.state == "cards" and self.autolevel:
                self.battle.take(self.battle.auto_pick(self.cards))
                self.resume()
        elif key in (pg.K_ESCAPE, pg.K_p) and self.state in ("play", "pause"):
            self.go("pause" if self.state == "play" else "play")
        elif key == pg.K_ESCAPE and self.state in ("options", "records"):
            self.close()
        else:
            for _, action, hotkey in self.buttons:
                if hotkey == key:
                    self.audio.cue("click")
                    action()
                    return
            if self.state == "hire":
                self.hiring.key(key)

    # ---------- 한 프레임 ----------
    def update(self, dt):
        self.age += dt
        self.wipe_ask, self.wiped = max(0.0, self.wipe_ask - dt), max(0.0, self.wiped - dt)
        if self.toasts:
            self.toasts[0][1] -= dt
            if self.toasts[0][1] <= 0:
                self.toasts.pop(0)
        if self.state == "logo" and self.age > .8:
            self.home()
        elif self.state == "hire":
            self.hiring.update(dt)
        elif self.state == "play":
            self.play(dt)
        elif self.state == "chest":
            self.chest_sounds(dt)
        elif self.state == "cards" and self.battle.bonus is not None:
            before, now = self.gacha(self.age - dt), self.gacha(self.age)
            if int(before) != int(now):
                self.audio.cue("gem" if now < GACHA_STEPS else "ting")  # 칸이 넘어가는 소리, 멈추는 소리

    def play(self, dt):
        run, keys = self.battle, pg.key.get_pressed()
        move = ((keys[pg.K_d] or keys[pg.K_RIGHT]) - (keys[pg.K_a] or keys[pg.K_LEFT]),
                (keys[pg.K_s] or keys[pg.K_DOWN]) - (keys[pg.K_w] or keys[pg.K_UP]))
        aim, fire = (self.mouse[0] - W // 2, self.mouse[1] - H // 2), pg.mouse.get_pressed()[0]
        if self.auto:
            aim, fire = run.auto_aim()
        run.update(dt, move, aim, fire, keys[pg.K_r])
        self.check()
        if run.hp <= 0 or run.won:
            self.ending = getattr(self, "ending", 0) + dt
            if self.ending > (1.8 if run.won else .5):  # 마지막 장면을 잠깐 보여 준다
                self.ending = 0
                self.finish_run(None)
                self.audio.music("win" if run.won else "lost")
                self.go("report")
        elif run.picks:
            self.pick = run.picks.pop(0)
            if self.pick == "box":
                self.chest = run.open_box()
                if self.autolevel and self.chest[0] != "combo":  # 조합은 자동이어도 보여 준다
                    self.audio.cue("level")
                    run.say("보급 상자: " + ", ".join(self.loot_name(item) for item in self.chest[1]), 2)
                    return
                self.go("chest")
                return
            self.cards = run.offer()
            if self.cards and self.autolevel:
                w, bonus = run.auto_pick(self.cards), run.bonus
                run.take(w)
                self.audio.cue("level")
                run.say(f"자동 레벨업: {WEAPONS[w][0]} Lv {run.weapons[w]}" + (f" · 덤 {PASSIVES[bonus][0]}" if bonus is not None else ""), 1.6)
            elif self.cards:
                self.audio.cue("level")
                self.go("cards")

    @staticmethod
    def loot_name(item):
        what, i = item
        return WEAPONS[i][0] + " 강화" if what == "weapon" else "멘탈 +1" if i is None else PASSIVES[i][0]

    # ---------- 그리기 ----------
    def draw(self):
        self.buttons = []
        getattr(self, "draw_" + self.state)()
        if self.toasts:
            self.draw_toast(*self.toasts[0])

    def draw_toast(self, name, left):
        """업적 달성 알림: 오른쪽에서 미끄러져 들어왔다가 나간다. 위쪽 안내 글과 가운데 경고 띠를 피한 자리."""
        x = W - 216 + 230 * max(0, 1 - min(3 - left, left) * 5)
        rect = pg.Rect(x, 180, 208, 36)
        panel(self.screen, rect, NAVY, GOLD)
        text(self.screen, "★", rect.x + 12, rect.y + 4, GOLD, 24, True)
        text(self.screen, "업적 달성!", rect.x + 44, rect.y + 4, DIM)
        text(self.screen, name, rect.x + 44, rect.y + 18, CREAM, bold=True)

    def draw_logo(self):
        self.screen.fill(NAVY)
        self.screen.blit(sprite("logo"), (W // 2 - sprite("logo").get_width() // 2, 110))

    def draw_title(self):
        s = self.screen
        s.blit(sprite("title"), (0, 0))
        text(s, "취업 서바이벌", MARGIN, 20, size=48, bold=True, shadow=True)
        text(s, "4년의 밤을 버티고, 졸업논문을 넘어, 첫 출근까지", MARGIN, 78, MINT, shadow=True)
        if self.best:
            text(s, f"최고 기록 {self.best:,}점", MARGIN, 96, GOLD, shadow=True)
        right = W - MARGIN
        self.button((right - 216, 182, 104, 28), "업적 · 도감 (A)", lambda: self.open("records"), pg.K_a)
        self.button((right - 104, 182, 104, 28), "설정 (O)", lambda: self.open("options"), pg.K_o)
        for i, (name, about, *_) in enumerate(MODES):
            rect = pg.Rect(right - 216, 216 + i * 34, 216, 30)
            self.button(rect, "", lambda i=i: self.start(i), pg.K_1 + i)
            text(s, f"{i + 1}. {name}", rect.x + 12, rect.y + 8, bold=True)
            text(s, about, rect.right - 12, rect.y + 8, DIM, align=1)
        text(s, "WASD 이동 · 마우스 조준 · R 장전 · F 자동 조준 · L 자동 레벨업 · M 소리 · F11 전체 화면", W // 2, H - 17, CREAM, align=.5, shadow=True)

    def draw_play(self):
        self.battle.draw(self.screen)
        self.battle.draw_hud(self.screen, self.auto, self.autolevel)
        if self.state == "play" and not self.auto:  # 조준점
            x, y = self.mouse
            for dx, dy, w, h in ((-8, 0, 5, 1), (4, 0, 5, 1), (0, -8, 1, 5), (0, 4, 1, 5)):
                self.screen.fill(CREAM, (x + dx, y + dy, w, h))

    def draw_cards(self):
        """무기 카드 세 장과, 그 아래에 이번에 덤으로 붙을 부가 요소."""
        s, run = self.screen, self.battle
        self.battle.draw(s)
        s.blit(shade(170), (0, 0))
        text(s, "레벨 업!", W // 2, 20, GOLD, 24, True, .5, True)
        text(s, "무기 하나를 고르세요 (1 · 2 · 3) · L 자동 레벨업", W // 2, 48, DIM, align=.5)
        for n, w in enumerate(self.cards):
            name, story, levels = WEAPONS[w]
            lv = run.weapons.get(w, 0)
            x = W // 2 - len(self.cards) * 94 + n * 188 + 4
            rect = pg.Rect(x, 68, 180, 206)
            hover = rect.collidepoint(self.mouse)
            if hover:
                rect.y -= 4
            panel(s, rect, PANEL2 if hover else PANEL, MINT if hover else LINE)
            mid, y = rect.centerx, rect.y
            s.blit(cell("weapons", w, 60, 5), (mid - 30, y + 8))
            text(s, name, mid, y + 70, bold=True, align=.5)
            text(s, "NEW!" if not lv else f"Lv {lv} → {lv + 1}", mid, y + 86, MINT if not lv else GOLD, bold=not lv, align=.5)
            for k, line in enumerate(story.split("|")):
                text(s, line, mid, y + 106 + k * 15, DIM, align=.5)
            for k, line in enumerate(wrap(levels[lv], 164, True)):
                text(s, line, mid, y + 144 + k * 15, MINT, bold=True, align=.5)
            mate, combo = partner(w)
            owned = run.weapon_level(mate) > 0
            text(s, f"조합: {combo} (+{WEAPONS[mate][0]}{' 보유' if owned else ''})", mid, y + 184, GOLD if owned else DIM, align=.5)
            self.hotspot(rect, lambda n=n: self.choose(n), pg.K_1 + n)
        self.draw_bonus(run.bonus)

    @staticmethod
    def gacha(t):
        """덤 뽑기 릴이 지금 몇 칸째인지. 처음엔 빠르고 끝에서 천천히 멈춘다."""
        return GACHA_STEPS * (1 - (1 - min(1, t / GACHA_TIME)) ** 3)

    def draw_bonus(self, perk):
        """카드 아래 띠: 어떤 무기를 고르든 함께 붙는 부가 요소. 가챠처럼 아이콘이 돌다가 멈춘다."""
        s, run = self.screen, self.battle
        rect = pg.Rect(W // 2 - 214, 284, 428, 56)
        roll = self.gacha(self.age)
        landed = perk is None or roll >= GACHA_STEPS
        panel(s, rect, NAVY, GOLD)
        if landed and self.age < GACHA_TIME + .4:  # 멈춘 순간 테두리가 번쩍인다
            pg.draw.rect(s, CREAM, rect.inflate(6, 6), 2, border_radius=6)
        text(s, "덤으로 받는 부가 요소" + (" 당첨!" if landed else " 뽑는 중..."), rect.x + 10, rect.y + 6, GOLD if landed else DIM, bold=landed)
        if perk is None:
            s.blit(sprite("heart"), (rect.x + 12, rect.y + 24))
            text(s, "모두 최고 단계! 대신 멘탈 +1", rect.x + 44, rect.y + 28, MINT, bold=True)
            return
        if not landed:  # 릴: 아이콘이 옆으로 줄지어 흐르다 가운데 금색 칸에 멈춘다. 마지막에 멈추는 것이 이번 덤
            reel, cx = pg.Rect(rect.x + 10, rect.y + 21, rect.width - 20, 30), rect.centerx
            s.set_clip(reel)
            for j in range(-6, 7):
                icon = self.small_icon(("p", (perk - GACHA_STEPS + int(roll) + j) % len(PASSIVES)))
                s.blit(icon, (cx - 14 + (j - roll % 1) * 36, reel.y + 1))
            s.set_clip(None)
            for side in (pg.Rect(reel.x, reel.y, cx - 19 - reel.x, 30), pg.Rect(cx + 19, reel.y, reel.right - cx - 19, 30)):
                s.blit(shade(150), side, side)  # 가운데 칸만 밝게
            pg.draw.rect(s, GOLD, (cx - 18, reel.y - 1, 36, 32), 2, border_radius=3)
            text(s, "두근두근", rect.right - 12, rect.y + 6, MINT, align=1)
            return
        name, effect = PASSIVES[perk]
        s.blit(self.small_icon(("p", perk)), (rect.x + 10, rect.y + 22))
        text(s, name, rect.x + 46, rect.y + 22, bold=True)
        text(s, stars(run.perks[perk] + 1, MAX_PERK), rect.x + 46, rect.y + 38, GOLD)
        text(s, effect, rect.right - 12, rect.y + 30, MINT, bold=True, align=1)

    def chest_stops(self):
        return [REEL_STOP + k * .35 for k in range(max(1, len(self.chest[1])))]

    def chest_sounds(self, dt):
        before, now, stops = self.age - dt, self.age, self.chest_stops()
        if before < CHEST_OPEN <= now:
            self.audio.cue("boom")
        elif any(before < t <= now for t in stops):
            self.audio.cue("level")
        elif CHEST_OPEN < now < stops[-1] and int(now * 14) != int(before * 14):
            self.audio.cue("gem")  # 칸이 돌아가는 소리
        if self.autolevel and now > stops[-1] + 1.4:  # 자동 레벨업이면 조합 장면을 보여 준 뒤 알아서 넘어간다
            self.resume()

    def draw_chest(self):
        """상자 열기: 흔들리다 열리고, 도구 칸이 슬롯머신처럼 돌다가 하나씩 멈춘다."""
        s, run = self.screen, self.battle
        kind, items = self.chest
        t, stops, cx = self.age, self.chest_stops(), W // 2
        run.draw(s)
        s.blit(shade(190), (0, 0))
        if t < CHEST_OPEN:
            box = pg.transform.scale_by(sprite("box"), 3)
            s.blit(box, (cx - box.get_width() // 2 + random.uniform(-1, 1) * 10 * t, 150 - box.get_height() // 2))
            text(s, "보급 상자", cx, 30, GOLD, 24, True, .5, True)
            return
        merge = kind == "combo"
        for i in range(12):  # 뒤에서 천천히 도는 금빛
            a = i * math.tau / 12 + t * .4
            pg.draw.polygon(s, "#2b2617", [(cx, 180), (cx + math.cos(a) * 420, 180 + math.sin(a) * 420), (cx + math.cos(a + .08) * 420, 180 + math.sin(a + .08) * 420)])
        title = "두근두근..." if t < stops[-1] else "무기 조합!" if merge else "대박 상자! 강화 3번" if len(items) == 3 else "보급 상자"
        text(s, title, cx, 26, GOLD, 24, True, .5, True)
        chest = sprite("chest")
        s.blit(chest, (cx - chest.get_width() // 2, 292 - chest.get_height() // 2))
        n = max(1, len(items))
        for k in range(n):
            x = cx + int((k - (n - 1) / 2) * (190 if merge else 150))
            rect = pg.Rect(x - (90 if merge else 66), 60, 180 if merge else 132, 196)
            done = t >= stops[k]
            panel(s, rect, PANEL2 if done else PANEL, GOLD if done else LINE)
            if not done:  # 무기 그림이 슬롯머신처럼 돈다
                roll = t * 16 + k * 5
                s.set_clip(rect.inflate(-8, -8))
                for j in (-1, 0, 1):
                    s.blit(cell("weapons", (int(roll) + j) % len(WEAPONS), 60, 5), (x - 30, rect.y + 60 + (j - roll % 1) * 66))
                s.set_clip(None)
                continue
            if merge:
                name, a, b, story, effect = COMBOS[items[k]]
                s.blit(glowing(COMBO + items[k]), (x - 34, rect.y + 8))
                text(s, f"{WEAPONS[a][0]} + {WEAPONS[b][0]}", x, rect.y + 80, DIM, align=.5)
                text(s, name, x, rect.y + 96, GOLD, bold=True, align=.5)
                lines = [(line, DIM) for line in story.split("|")] + [(line, MINT) for line in effect.split("|")]
            else:
                what, i = items[k]
                if what == "weapon":
                    lv = run.weapons[i]
                    s.blit(cell("weapons", i, 60, 5), (x - 30, rect.y + 12))
                    text(s, WEAPONS[i][0], x, rect.y + 80, bold=True, align=.5)
                    text(s, f"Lv {lv - 1} → {lv}", x, rect.y + 96, GOLD, align=.5)
                    lines = [(line, MINT) for line in wrap(WEAPONS[i][2][lv - 1], 120, True)]
                elif i is None:
                    s.blit(sprite("heart"), (x - 11, rect.y + 40))
                    text(s, "멘탈 +1", x, rect.y + 80, MINT, bold=True, align=.5)
                    lines = []
                else:
                    name, effect = PASSIVES[i]
                    s.blit(pg.transform.scale_by(self.small_icon(("p", i)), 2), (x - 28, rect.y + 14))
                    text(s, name, x, rect.y + 80, bold=True, align=.5)
                    text(s, stars(run.perks[i], MAX_PERK), x, rect.y + 96, GOLD, align=.5)
                    lines = [(line, MINT) for line in wrap(effect, 120, True)]
            for j, (line, color) in enumerate(lines):
                gap = 8 if merge and j >= 2 else 0  # 조합은 이야기와 효과 사이를 띄운다
                text(s, line, x, rect.y + 120 + j * 16 + gap, color, bold=color == MINT, align=.5)
        if t > stops[-1] + .35:
            text(s, "클릭 또는 Enter로 계속", cx, H - 24, CREAM, align=.5, shadow=True)
            self.hotspot((0, 0, W, H), self.resume, pg.K_RETURN)
            self.hotspot((0, 0, 0, 0), self.resume, pg.K_SPACE)

    def draw_pause(self):
        s = self.screen
        self.battle.draw(s)
        s.blit(shade(190), (0, 0))
        text(s, "잠깐 쉬는 시간", W // 2, 40, size=24, bold=True, align=.5)
        self.button((220, 84, 200, 28), "계속하기 (Enter)", self.resume, pg.K_RETURN, chosen=True)
        self.button((220, 118, 200, 28), "소리 켜기 (M)" if self.audio.muted else "소리 끄기 (M)", self.audio.toggle)
        self.button((220, 152, 200, 28), "설정 (O)", lambda: self.open("options"), pg.K_o)
        self.button((220, 186, 200, 28), "처음으로", self.home)
        self.draw_tools(14, 222)

    def draw_options(self):
        s = self.screen
        if self.back == "pause":
            self.battle.draw(s)
        else:
            s.blit(sprite("title"), (0, 0))
        s.blit(shade(200), (0, 0))
        text(s, "설정", W // 2, 30, size=24, bold=True, align=.5)
        rows = [(name, f"{self.options[key]:.0%}" if isinstance(self.options[key], float) else "켜기" if self.options[key] else "끄기",
                 lambda key=key: self.cycle(key)) for key, (name, _) in OPTIONS.items()]
        rows.append(("첫 판 도움말", "다시 보기" if self.tips else "다음 판부터 나와요", self.reset_tips))
        if self.back != "pause":  # 판 도중에 지우면 진행 중인 기록이 다시 쌓이므로 처음 화면에서만
            rows.append(("모든 기록 지우기", "지웠어요" if self.wiped else "한 번 더 누르면 지워요" if self.wipe_ask else "업적·도감·최고 기록", self.wipe))
        for i, (name, value, action) in enumerate(rows):
            rect = pg.Rect(170, 64 + i * 31, 300, 27)
            self.button(rect, "", action, pg.K_1 + i)
            warn = action == self.wipe
            text(s, f"{i + 1}. {name}", rect.x + 12, rect.y + 6, CORAL if warn else CREAM)
            text(s, value, rect.right - 12, rect.y + 6, CORAL if warn and self.wipe_ask else MINT, bold=True, align=1)
        text(s, "누를 때마다 값이 바뀌어요 · 숫자 키로도 바꿀 수 있어요", W // 2, 254, DIM, align=.5)
        self.button((220, 280, 200, 28), "돌아가기 (Enter)", self.close, pg.K_RETURN, chosen=True)

    def draw_records(self):
        """업적 13개와 무기 도감 15칸 (한 번이라도 손에 넣은 무기만 그림이 보인다)."""
        s = self.screen
        s.blit(sprite("title"), (0, 0))
        s.blit(shade(215), (0, 0))
        text(s, "업적 · 도감", MARGIN, 12, GOLD, 24, True, shadow=True)
        text(s, f"업적 {len(self.done)}/{len(ACHIEVEMENTS)} · 도감 {len(self.seen)}/{len(WEAPONS) + len(COMBOS)}", W - MARGIN, 22, DIM, align=1)
        for i, (key, (name, about)) in enumerate(ACHIEVEMENTS.items()):
            got, x, y = key in self.done, MARGIN + i % 2 * 300, 46 + i // 2 * 27
            panel(s, (x, y, 292, 24), PANEL if got else NAVY, GOLD if got else LINE)
            text(s, "★" if got else "☆", x + 8, y + 5, GOLD if got else LINE)
            text(s, name, x + 24, y + 5, CREAM if got else DIM, bold=got)
            text(s, about, x + 284, y + 5, MINT if got else DIM, align=1)
        text(s, "무기 도감 (그림에 마우스를 올리면 이름)", MARGIN, 242, DIM)
        icons = list(range(len(WEAPONS))) + [COMBO + k for k in range(len(COMBOS))]
        step = (W - 2 * MARGIN - 28) / (len(icons) - 1)
        info = "아직 손에 넣지 못한 무기는 검게 보여요"
        for n, w in enumerate(icons):
            rect = pg.Rect(round(MARGIN + n * step), 260, 28, 28)
            icon = self.small_icon(("w", w))
            s.blit(icon if w in self.seen else silhouette(icon), rect)
            if rect.collidepoint(self.mouse):
                name = WEAPONS[w][0] if w < COMBO else COMBOS[w - COMBO][0]
                info = (f"{name} · " + (WEAPONS[w][1] if w < COMBO else COMBOS[w - COMBO][3]).replace("|", " ")) if w in self.seen else "???"
        text(s, info, W // 2, 296, CREAM, align=.5)
        self.button((220, 322, 200, 28), "돌아가기 (Enter)", self.close, pg.K_RETURN, chosen=True)

    def draw_tools(self, x, y, cols=20):
        """가진 무기(레벨)와 부가 요소(단계)."""
        run, s = self.battle, self.screen
        text(s, "무기", x, y, DIM)
        for n, w in enumerate(run.weapons):
            px = x + n * 31
            s.blit(self.small_icon(("w", w)), (px, y + 15))
            text(s, "조합" if w >= COMBO else f"Lv{run.weapons[w]}", px + 14, y + 43, GOLD, align=.5)
        perks = [i for i in range(len(PASSIVES)) if run.perks[i]]
        text(s, f"부가 요소 {len(perks)}개", x, y + 62, DIM)
        for n, i in enumerate(perks):
            px, py = x + n % cols * 31, y + 77 + n // cols * 38
            s.blit(self.small_icon(("p", i)), (px, py))
            text(s, f"★{run.perks[i]}", px + 14, py + 27, GOLD, align=.5)

    def small_icon(self, key):
        """("w", 무기 번호) 또는 ("p", 부가 요소 번호)의 28픽셀 아이콘."""
        self.icons = getattr(self, "icons", {})
        if key not in self.icons:
            kind, i = key
            image = (glowing(i) if i >= COMBO else cell("weapons", i, 60, 5)) if kind == "w" else cell("perks", i, 60, 5)
            self.icons[key] = pg.transform.smoothscale(image, (28, 28))
        return self.icons[key]

    def draw_report(self):
        s, run = self.screen, self.battle
        done = run.course == 8  # 보스까지 갔다면 8과목을 모두 들은 것이므로 지원할 수 있다
        s.blit(sprite("title" if run.won else "lost"), (0, 0))
        s.blit(shade(130), (0, 0))
        title = "졸업을 축하합니다!" if run.won else "논문은 다음 학기에..." if done else "번아웃, 잠시 휴학합니다"
        text(s, title, 20, 12, MINT if run.won else CORAL, 24, True, shadow=True)
        panel(s, (20, 46, 250, 262))
        text(s, "성적표", 32, 54, GOLD, bold=True)
        for i, name in enumerate(COURSES):
            y, taken = 76 + i * 18, i < run.course
            text(s, f"{i // 2 + 1}학년 {name}", 32, y, CREAM if taken else LINE)
            if run.attended[i]:
                text(s, "출석", 218, y, MINT, align=1)
            text(s, grade(run.course_point(i)) if taken else "-", 256, y, MINT if taken else LINE, bold=True, align=1)
        pg.draw.line(s, LINE, (32, 224), (258, 224))
        for n, (name, value) in enumerate((("평균 학점", f"{run.gpa:.2f}"), ("물리친 과제", f"{run.kills}개"), ("맞은 횟수", f"{run.hits}번"), ("생존 시간", f"{int(run.time) // 60}분 {int(run.time) % 60}초"))):
            text(s, name, 32, 230 + n * 18, DIM)
            text(s, value, 256, 230 + n * 18, GOLD if n == 0 else CREAM, bold=n == 0, align=1)
        panel(s, (280, 46, 340, 262))
        text(s, "자격증", 292, 54, GOLD, bold=True)
        for i, name in enumerate(CERTS):
            text(s, ("★ " if run.licensed(i) else "☆ ") + name, 292 + i % 2 * 160, 74 + i // 2 * 17, CREAM if run.licensed(i) else DIM)
        self.draw_tools(292, 134, 7)  # 마스코트를 가리지 않게 일곱 칸씩
        s.blit(sprite("mascot"), (512, 206))
        cheer = "이제 첫 출근을 향해 가 보자!" if run.won else "괜찮아, 여기까지 온 것도 실력이야." if done else "푹 쉬고 다시 시작하면 돼."
        text(s, cheer, 504, 286, MINT, align=1)
        if done:
            self.button((280, 318, 222, 28), "취업하러 가기 (Enter)", self.apply, pg.K_RETURN, chosen=True)
        else:
            self.button((280, 318, 222, 28), "복학하기 (Enter)", self.retry, pg.K_RETURN, chosen=True)
        self.button((510, 318, 110, 28), "처음으로", self.home)

    def draw_hire(self):
        self.hiring.draw(self.screen)

    def run(self):
        clock = pg.time.Clock()
        while True:
            dt = min(.034, clock.tick(60) / 1000)
            old, self.mouse = self.mouse, pg.mouse.get_pos()
            self.mouse_moved = old != self.mouse
            for e in pg.event.get():
                self.event(e)
            self.update(dt)
            self.draw()
            pg.display.flip()


if __name__ == "__main__":
    Game().run()
