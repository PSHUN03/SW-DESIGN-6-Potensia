"""전투: 이동, 사격, 적의 행동, 수업별 학점, 화면 그리기."""
import math
import random
from collections import Counter
from functools import lru_cache

import pygame as pg
from campusmap import BLOCK_H, BLOCK_W, CELL, around, door, hall_at, halls_near, props_in
from data import CERTS, COMBO, COMBOS, COURSE_HALL, COURSES, EXAMS, FINALS, HALLS, MAX_LEVEL, MAX_PERK, MODES, PASSIVES, PICKUPS, SLOTS, TIPS, VILLAINS, WEAPONS, grade
from ui import CORAL, CREAM, DIM, GOLD, H, LINE, MINT, NAVY, W, cell, font, panel, shade, sprite, text

COURSE_TIME = 15  # 수업 하나의 기준 길이(초). 8과목이면 2분. 취준생은 MODES의 길이만큼 늘어난다
CERT_GOAL = 2  # 자격증책을 이만큼 잡으면 취득
ATTEND_TIME = 3  # 강의실 앞 출석 구역에 이만큼 머무르면 출석
REST_TIME = 2  # 벤치 옆에서 이만큼 쉬면 멘탈 회복
EXAM_TIME = 9  # 시험 주간의 길이(초)
WARNING = 2.4  # 보스 등장 전 경고 시간(초)
ARENA = 260  # 보스 결투장 반지름 (돌진 한 번 거리 200보다 넉넉하게)
MAX_ENEMIES = 170
ENEMY_HP = 2.5  # 보스 말고 적 체력 배율 (무기 4칸·레벨업으로 쉬워진 만큼 올린다. 12/10 봇 측정으로 2.2 → 2.5)
ARMS = 0.8  # 볼펜 말고 저절로 공격하는 무기들의 피해 배율 (난이도 조절용)
JOKBO = .004  # 적이 족보(자석)를 떨어뜨릴 확률
VILLAIN_TIME = 30  # 중간·기말 보스를 이 안에 못 잡으면 사라진다
# 졸업논문의 난이도별 규칙 (체력 배율, 원형 탄막 수, 부채꼴 탄 수, 탄 속도 배율, 공격 간격 배율, 돌진 속도)
# 취준생은 여기에 더해 체력이 2/3, 1/3 아래로 떨어질 때마다 심사 단계가 올라 새 공격이 붙는다
BOSS_RULES = ((.75, 12, 5, .85, 1.3, 210), (1, 18, 7, 1, 1, 250), (2.0, 26, 11, 1.25, .65, 320))  # 취준생: 줍는 봇 보스전 승률 73% → 10%
AMBIENT = ((168, 178, 205), (146, 158, 192), (124, 138, 176), (104, 118, 160))  # 학년이 오를수록 밤이 깊어진다

# 종류: 체력, 속도, 반지름, 경험치
KINDS = {"book": (9, 44, 13, 1), "tome": (60, 32, 16, 6), "clock": (22, 50, 13, 2), "ghost": (18, 42, 13, 2),
         "villain": (160, 42, 28, 30), "final": (220, 36, 32, 45), "boss": (1050, 30, 44, 0)}


class Enemy:
    __slots__ = ("kind", "x", "y", "hp", "full", "speed", "radius", "flash", "kx", "ky", "clock", "mode", "vx", "vy", "orb", "cert", "phase", "aim",
                 "burst", "rank", "redo")

    def __init__(self, kind, x, y, tough, cert=None):
        hp, self.speed, self.radius, _ = KINDS[kind]
        self.kind, self.x, self.y, self.cert = kind, x, y, cert
        self.hp = self.full = hp * tough * (1 if kind == "boss" else ENEMY_HP)
        self.flash = self.kx = self.ky = self.mode = self.vx = self.vy = self.orb = self.aim = 0
        self.burst = self.rank = self.redo = 0  # 남은 연속 사격 수, 졸업논문의 심사 단계, 이어서 할 돌진 수
        self.clock = random.uniform(.5, 2)
        self.phase = random.random() * 4


class Shot:
    """날아가는 무기 하나. 관통, 튕김, 유도, 폭발을 무기마다 다르게 준다."""
    __slots__ = ("x", "y", "vx", "vy", "life", "pierce", "hit", "damage", "image", "bounce", "homing", "blast")

    def __init__(self, x, y, angle, speed, life, damage, image, pierce=1, bounce=0, homing=0, blast=0):
        self.x, self.y, self.vx, self.vy = x, y, math.cos(angle) * speed, math.sin(angle) * speed
        self.life, self.damage, self.image, self.pierce = life, damage, image, pierce
        self.bounce, self.homing, self.blast, self.hit = bounce, homing, blast, set()


# ---------- 미리 그려 두는 그림 ----------

@lru_cache(None)
def frames(name):
    """한 장짜리 그림을 좌우로 흔들고 눌러서 움직이는 4장(평소, 하얀 피격용)으로 만든다."""
    base, out = sprite(name), []
    w, h = base.get_size()
    for angle, squash in ((0, 1), (6, .94), (0, .9), (-6, .94)):
        image = pg.transform.rotate(pg.transform.scale(base, (round(w * (2 - squash)), round(h * squash))), angle)
        white = image.copy()
        white.fill((255, 255, 255), special_flags=pg.BLEND_RGB_ADD)
        out.append((image, white))
    return out


def subject(word):
    """'빌런이', '악마가'처럼 받침에 맞는 조사를 붙인다."""
    return word + ("이" if (ord(word[-1]) - 0xAC00) % 28 else "가")


@lru_cache(None)
def runner(mode, index, left, white):
    """난이도마다 다른 주인공: 새내기는 후드티 신입생, 재학생은 가방 멘 학생, 취준생은 정장."""
    image = pg.transform.flip(sprite(("player0", "player", "player2")[mode]).subsurface((index * 40, 0, 40, 44)), left, False)
    if white:
        image.fill((170, 170, 170), special_flags=pg.BLEND_RGB_ADD)
    return image


@lru_cache(None)
def light(radius, color):
    """가운데가 밝은 동그란 빛."""
    image = pg.Surface((radius * 2, radius * 2))
    for r in range(radius, 0, -3):
        f = (1 - r / radius) ** 1.4
        pg.draw.circle(image, [int(c * f) for c in color], (radius, radius), r)
    return image


@lru_cache(None)
def cloud(radius):
    """폭발 구름 8장: 크림색 섬광 → 민트 → 어두운 연기로 흩어진다."""
    rng, out = random.Random(radius), []
    blobs = [(rng.uniform(0, math.tau), rng.uniform(.2, .75), rng.uniform(.25, .5)) for _ in range(16)]
    for i in range(8):
        f = i / 7
        image = pg.Surface((radius * 2 + 8,) * 2, pg.SRCALPHA)
        mid = radius + 4
        if radius >= 40:  # 무기 폭발은 겹쳐도 적이 보이게 반투명으로
            image.set_alpha(165)
        color = (CREAM, CREAM, MINT, MINT, "#37a48b", "#256f6b", "#1a4b52", "#16333f")[i]
        for a, d, r in blobs:
            spread = radius * d * (.4 + .6 * f ** .5)
            pg.draw.circle(image, color, (mid + math.cos(a) * spread, mid + math.sin(a) * spread), max(1, radius * r * (1.15 - f)))
        out.append(image)
    return out


@lru_cache(None)
def shadow(width):
    image = pg.Surface((width, width // 3), pg.SRCALPHA)
    pg.draw.ellipse(image, (4, 8, 18, 110), image.get_rect())
    return image


@lru_cache(None)
def tint(color):
    """화면 전체에 곱할 색판. fill에 혼합 옵션을 주는 것보다 blit이 30배쯤 빠르다."""
    image = pg.Surface((W, H))
    image.fill(color)
    return image


@lru_cache(None)
def mini(weapon, size):
    """무기 아이콘 작은 판 (조합 무기도 같은 그림판에 이어 그려져 있다)."""
    return pg.transform.smoothscale(cell("weapons", weapon, 60, 5), (size, size))


@lru_cache(720)
def turned(name, degrees):
    return pg.transform.rotate(sprite(name), degrees)


@lru_cache(None)
def faded(name, alpha):
    """반투명(건물 뒤에 있을 때)이나 어둡게(다 쓴 자판기·벤치) 만든 그림."""
    image = sprite(name).copy()
    if alpha < 255:
        image.set_alpha(alpha)
    else:
        image.fill((95, 100, 125), special_flags=pg.BLEND_RGB_MULT)
    return image


class Battle:
    def __init__(self, audio, mode, options=None, tips=None):
        """options: 설정 화면의 값, tips: 이미 본 도움말 (주면 새로 본 것을 여기에 더한다. 없으면 도움말을 띄우지 않는다)"""
        self.audio, self.mode, self.options = audio, mode, options or {}
        self.tips = set(TIPS) if tips is None else tips
        self.tip, self.tip_time, self.tip_queue = "", 0, []
        _, _, self.crowd, self.tough, self.hp, _, course = MODES[mode]
        self.pace = course / COURSE_TIME  # 취준생은 3배 느리게 흘러 무기를 키울 시간이 생긴다
        self.base_hp = self.hp
        self.x = self.y = self.time = 0.0
        self.aim, self.moving, self.left = (1, 0), False, False
        self.weapons = {0: 1}  # 가진 무기와 레벨 (볼펜으로 시작). 조합 무기는 COMBO + 번호
        self.perks = Counter()  # 부가 요소 단계
        self.bonus = None  # 이번 레벨업에 덤으로 붙을 부가 요소 (카드 아래에 미리 보여 준다)
        self.timers = Counter()  # 무기마다 다음 공격까지 남은 시간
        self.zones, self.sweeps, self.falls = [], [], []  # 끈끈이 메모, 자 휘두르기, 떨어지는 책
        self.level, self.xp, self.kills, self.hits = 1, 0, 0, 0
        self.picks = []  # 열어야 할 카드 선택 ("level" 또는 "box")
        self.course = 0
        self.met, self.beaten, self.hurts = [0] * 8, [0] * 8, [0] * 8  # 과목별 나온 적, 잡은 적, 맞은 횟수
        self.attend, self.attended = 0, [False] * 8  # 지금 과목의 출석 진행(초), 과목별 출석 여부
        self.hall = None  # 지금 과목의 강의실 건물
        self.used, self.dents, self.rest = set(), {}, 0  # 다 쓴 자판기·벤치·가로등, 소품에 맞힌 횟수, 벤치 휴식(초)
        self.exams, self.exam = list(EXAMS), None  # 남은 시험 주간, 지금 시험 주간 (이름, 끝나는 시각)
        self.freeze = self.vacuum = self.warning = self.white = 0
        self.jokbo_out = False  # 족보가 필드에 있는지 (한 권만 떨어진다)
        self.villain, self.villain_down = None, False  # 중간고사에 나오는 중간 보스, 물리쳤는지
        self.final, self.final_down = None, False  # 기말고사에 나오는 기말 보스, 물리쳤는지
        self.arena, self.squeeze = None, 0  # 보스 결투장 가운데, 결투장이 좁아진 만큼
        self.certs = [0] * 5
        self.ammo, self.cool, self.reloading = self.magazine, 0, 0
        self.safe = self.caffeine = self.spawn = self.shield = self.regen = self.spin = 0
        self.next_tome = 5
        self.boss, self.won = None, False
        self.enemies, self.shots, self.bullets, self.drops = [], [], [], []
        self.sparks, self.numbers, self.booms, self.rays = [], [], [], []
        self.shake = self.stop = self.red = 0
        self.notice, self.notice_time = f"1학년 1학기 · {COURSES[0]} · {HALLS[COURSE_HALL[0]][0]}에서 출석", 3
        self.lightmap = pg.Surface((W, H))
        self.hint("move")

    # ---------- 무기와 부가 요소로 바뀌는 능력치 ----------
    @property
    def maxhp(self):
        return self.base_hp + self.perks[3]

    @property
    def magazine(self):
        return 10 + 3 * self.perks[12] + 5 * self.combo(0)

    @property
    def power(self):
        return 10 * (1 + .15 * self.perks[5])

    def combo(self, k):
        return COMBO + k in self.weapons

    def weapon_level(self, w):
        """무기 레벨. 조합에 들어간 무기는 최고 레벨로 친다 (회사 우대 조건용)."""
        if w in self.weapons:
            return self.weapons[w]
        return MAX_LEVEL if any(self.combo(k) and w in (a, b) for k, (_, a, b, *_) in enumerate(COMBOS)) else 0

    @property
    def stage(self):
        """과목 15초 기준으로 센 진행 시간. 과목, 시험 주간, 적이 세지는 정도는 모두 이 시간을 따른다."""
        return self.time / self.pace

    @property
    def year(self):
        return min(4, self.course // 2 + 1)

    def course_point(self, i):
        """과목 평점: 나온 적을 얼마나 잡았는지에서 맞은 횟수만큼 깎고, 출석하면 반 등급 올린다."""
        ratio = min(1, self.beaten[i] / max(1, self.met[i]) * 1.12) - .09 * self.hurts[i]
        return max(0.0, min(4.5, round(ratio * 9) / 2 + .5 * self.attended[i]))

    @property
    def gpa(self):
        done = range(8) if self.boss or self.won else range(max(1, self.course))
        return min(4.5, sum(self.course_point(i) for i in done) / len(done) + .1 * self.perks[0])

    def licensed(self, i):
        return self.certs[i] >= CERT_GOAL

    # ---------- 카드와 상자 ----------
    def roll_perk(self):
        pool = [i for i in range(len(PASSIVES)) if self.perks[i] < MAX_PERK]
        return random.choice(pool) if pool else None

    def gain(self, perk):
        """부가 요소 하나를 붙인다. 모두 최고 단계면 멘탈 회복으로 대신한다."""
        if perk is None:
            self.hp = min(self.maxhp, self.hp + 1)
            return
        self.perks[perk] += 1
        if perk == 3:  # 장학금은 늘어난 칸도 채워 준다
            self.hp += 1

    def offer(self):
        """무기 카드 세 장 (가진 무기 강화를 하나 이상 섞는다). 덤으로 줄 부가 요소도 미리 뽑아 둔다.
        고를 무기가 없으면 덤만 주고 빈 목록을 돌려준다."""
        self.bonus = self.roll_perk()
        merged = {w for k, (_, a, b, *_) in enumerate(COMBOS) if self.combo(k) for w in (a, b)}
        owned = [w for w, lv in self.weapons.items() if w < COMBO and lv < MAX_LEVEL]
        fresh = [w for w in range(len(WEAPONS)) if w not in self.weapons and w not in merged] if len(self.weapons) < SLOTS else []
        first = [random.choice(owned)] if owned else []
        rest = [w for w in owned + fresh if w not in first]
        cards = first + random.sample(rest, min(3 - len(first), len(rest)))
        random.shuffle(cards)
        if not cards:
            self.take(None)
            self.say("모든 무기 최고 레벨! 덤만 받았다", 1.5)
        return cards

    def auto_pick(self, cards):
        """자동 레벨업이 고를 카드: 조합 짝을 가진 무기 > 빈 칸을 채울 새 무기 > 레벨이 높은 무기."""
        def worth(w):
            _, a, b, *_ = next(c for c in COMBOS if w in c[1:3])
            mate = b if w == a else a
            return (self.weapon_level(mate) > 0, w not in self.weapons, self.weapons.get(w, 0), -w)
        return max(cards, key=worth)

    def take(self, weapon):
        """고른 무기를 얻거나 한 레벨 올리고, 미리 뽑아 둔 덤을 붙인다."""
        if weapon is not None:
            self.weapons[weapon] = self.weapons.get(weapon, 0) + 1
        self.gain(self.bonus)
        self.bonus = None
        self.safe = max(self.safe, .6)  # 카드를 고르고 돌아온 직후 잠깐 보호

    def combo_ready(self):
        return [k for k, (_, a, b, *_) in enumerate(COMBOS)
                if a in self.weapons and b in self.weapons and MAX_LEVEL in (self.weapons[a], self.weapons[b])]

    def open_box(self):
        """상자 결과를 정해서 바로 적용한다. 조합할 수 있으면 조합, 아니면 가진 무기 강화 1번(25%는 3번).
        올릴 무기가 없으면 부가 요소를 준다. 돌려주는 값: ("combo", [번호]) 또는 ("items", [("weapon"|"perk", 번호)])"""
        self.safe = max(self.safe, .6)
        ready = self.combo_ready()
        if ready:
            k = random.choice(ready)
            _, a, b, *_ = COMBOS[k]
            del self.weapons[a], self.weapons[b]  # 두 무기가 합쳐져 한 칸이 빈다
            self.weapons[COMBO + k] = MAX_LEVEL
            return "combo", [k]
        out = []
        for _ in range(3 if random.random() < .25 else 1):
            pool = [w for w, lv in self.weapons.items() if w < COMBO and lv < MAX_LEVEL and ("weapon", w) not in out]
            if pool:
                w = random.choice(pool)
                self.weapons[w] += 1
                out.append(("weapon", w))
            else:
                perk = self.roll_perk()
                self.gain(perk)
                out.append(("perk", perk))
        return "items", out

    # ---------- 한 프레임 진행 ----------
    def update(self, dt, move, aim, fire, reload):
        if self.stop > 0:  # 큰 타격 때 아주 잠깐 멈춰 손맛을 준다
            self.stop -= dt
            return
        self.time += dt
        self.shake, self.red = max(0, self.shake - dt * 14), max(0, self.red - dt * 2)
        self.notice_time -= dt
        self.safe, self.caffeine = max(0, self.safe - dt), max(0, self.caffeine - dt)
        self.advance_course()
        self.events(dt)
        self.walk(dt, move)
        self.shoot(dt, aim, fire, reload)
        self.summon(dt)
        self.move_enemies(dt)
        self.gadgets(dt)
        self.move_shots(dt)
        if self.freeze <= 0:
            self.move_bullets(dt)
        self.collect(dt)
        self.campus(dt)
        self.age_effects(dt)
        self.enemies = [e for e in self.enemies if e.hp > 0]

    def advance_course(self):
        course = min(8, int(self.stage / COURSE_TIME))
        if course == self.course:
            return
        done, self.course, self.attend = self.course, course, 0  # 출석 진행은 과목마다 새로
        result = f"{COURSES[done]} {grade(self.course_point(done))}"
        if course == 8:
            # 남은 과제를 모두 날려 보스와 일대일로 시작한다
            self.drops += [[e.x, e.y, "gem", KINDS[e.kind][3]] for e in self.enemies]
            self.booms += [[e.x, e.y, 0, 16] for e in self.enemies]
            self.enemies.clear()
            self.bullets.clear()
            self.exam, self.freeze, self.villain, self.final = None, 0, None, None
            self.warning, self.arena = WARNING, (self.x, self.y)
            self.say(f"{result}  ▶  최종 심사 · 졸업논문", 3.5)
            self.audio.music("boss")
            self.audio.cue("warn")
            return
        self.say(f"{result}  ▶  {COURSES[course]} · {HALLS[COURSE_HALL[course]][0]}에서 출석", 3)
        self.audio.cue("level")
        if course % 2 == 0:  # 학년이 오를 때마다 보급 상자
            self.drops.append([self.x + 40, self.y - 30, "box", 0])

    def events(self, dt):
        """시험 주간, 보스 경고, 필드 아이템 효과의 남은 시간."""
        self.freeze, self.vacuum, self.white = max(0, self.freeze - dt), max(0, self.vacuum - dt), max(0, self.white - dt)
        if self.warning > 0:
            self.warning -= dt
            if self.warning <= 0:
                ax, ay = self.arena
                self.boss = Enemy("boss", ax, ay - 150, self.tough * (1 + .1 * self.level) * BOSS_RULES[self.mode][0])
                self.enemies.append(self.boss)
                self.shake, self.vacuum = 10, 1.2  # 결투장 밖에 남은 보석도 모두 거둔다
                self.audio.cue("boom")
            return
        if self.exams and self.stage >= self.exams[0][0] and self.course < 8:
            name = self.exams.pop(0)[1]
            self.exam = name, self.time + EXAM_TIME
            self.encircle()
            self.audio.cue("warn")
            self.summon_villain("villain" if name == EXAMS[0][1] else "final")
        for kind, gone in (("villain", "잠수를 탔다… 과제만 남았다"), ("final", "사라졌다… 이번 기말은 아슬아슬")):
            rival = getattr(self, kind)
            if rival and rival.clock <= 0:
                rival.hp = 0  # 잡지 못하면 보상 없이 사라진다
                setattr(self, kind, None)
                self.say(f"{subject(self.rival_name(kind))} {gone}", 2.5)
                self.audio.cue("buzz")
        if self.exam and self.time >= self.exam[1]:
            self.drops.append([self.x + 30, self.y - 36, "box", 0])
            self.say(f"{self.exam[0]} 통과! 보급 상자가 떨어졌다", 2)
            self.audio.cue("level")
            self.exam = None

    def encircle(self):
        """시험 주간: 과제가 사방에서 원을 그리며 한꺼번에 조여 온다."""
        tough = self.tough * (1 + min(self.stage, 120) / 100)
        for i in range(34):
            a = i * math.tau / 34
            self.enemies.append(Enemy("book", self.x + math.cos(a) * 330, self.y + math.sin(a) * 230, tough))

    def rival_name(self, kind, line=0):
        """중간 보스(villain)나 기말 보스(final)의 이름(line=0)이나 대사(line=1)."""
        return (VILLAINS if kind == "villain" else FINALS)[self.mode][line]

    def summon_villain(self, kind="villain"):
        """시험 주간의 보스를 부른다: 중간고사는 중간 보스, 기말고사는 기말 보스."""
        a = random.uniform(0, math.tau)
        rival = Enemy(kind, self.x + math.cos(a) * 200, self.y + math.sin(a) * 140, self.tough * (1 + min(self.stage, 120) / 100))
        rival.clock, rival.vx = VILLAIN_TIME, 1.5 if kind == "villain" else 3  # 사라지기까지 남은 시간, 첫 공격까지 남은 시간 (기말 보스는 포위가 풀릴 즈음)
        setattr(self, kind, rival)
        self.enemies.append(rival)
        self.met[self.course] += 1
        self.say(f"{self.rival_name(kind)} 등장! \"{self.rival_name(kind, 1)}\"", 2.5)
        self.audio.cue("villain")

    def look(self, e):
        """적 그림 이름. 일반 몬스터와 중간·기말 보스는 난이도마다 그림이 다르다 (재학생은 원래 그림)."""
        if e.kind in ("villain", "final"):
            return f"{e.kind}{self.mode}"
        return e.kind if e.kind == "boss" or self.mode == 1 else f"{e.kind}{self.mode}"

    @property
    def arena_r(self):
        """보스 결투장 반지름. 경고 동안 바깥에서 좁혀 오고, 취준생 마지막 심사에서는 더 좁아진다."""
        return ARENA - self.squeeze + 160 * max(0, self.warning) / WARNING

    def fence(self, x, y, r):
        """결투장 안으로 되돌린다."""
        ax, ay = self.arena
        dx, dy = x - ax, y - ay
        d = math.hypot(dx, dy)
        limit = self.arena_r - r
        return (ax + dx / d * limit, ay + dy / d * limit) if d > limit else (x, y)

    def say(self, message, seconds):
        self.notice, self.notice_time = message, seconds

    def hint(self, key):
        """그 상황을 처음 만났을 때 한 번만 화면 아래에 도움말을 띄운다."""
        if key not in self.tips:
            self.tips.add(key)
            self.tip_queue.append(TIPS[key])

    def walk(self, dt, move):
        length = math.hypot(*move)
        self.moving = length > 0
        if self.moving:
            speed = 92 * (1 + .1 * self.perks[10]) * (1.2 if self.caffeine else 1) * dt / length
            self.x, self.y = self.x + move[0] * speed, self.y + move[1] * speed
        if self.arena and not self.won:
            self.x, self.y = self.fence(self.x, self.y, 8)

    def shoot(self, dt, aim, fire, reload):
        length = math.hypot(*aim)
        if length:
            self.aim = aim[0] / length, aim[1] / length
            self.left = aim[0] < 0
        self.cool -= dt
        if self.reloading > 0:
            self.reloading -= dt
            if self.reloading <= 0:
                self.ammo = self.magazine
                self.audio.cue("reload")
            return
        if self.ammo <= 0 or (reload and self.ammo < self.magazine):
            self.reloading = self.reload_time
            return
        if not fire or self.cool > 0:
            return
        self.ammo -= 1
        # 조준 사격: 볼펜(레벨마다 강해짐) 또는 볼펜과 샤프를 합친 만년필
        pen = self.combo(0)
        lv = MAX_LEVEL if pen else self.weapons[0]
        self.cool = .23 / ((1.25 if lv >= 4 else 1) * (1.4 if pen else 1) * (1.5 if self.caffeine else 1))
        count = 3 if lv >= 5 else 2 if lv >= 3 else 1
        damage = self.power * (1.25 if lv >= 2 else 1) * (1.8 if pen else 1)
        angle = math.atan2(self.aim[1], self.aim[0])
        for i in range(count):
            a = angle + (i - (count - 1) / 2) * .15 + random.uniform(-.03, .03)
            self.shots.append(Shot(self.x + math.cos(a) * 14, self.y - 8 + math.sin(a) * 14, a, 360, .8, damage,
                                   "fpen" if pen else "pen", 99 if pen else 1 + (lv >= 5)))
        self.shake = max(self.shake, 1)
        self.audio.cue("shot")

    def auto_aim(self):
        """가장 가까운 적의 방향과, 쏠 만한 거리인지를 알려 준다."""
        target = min(self.enemies, key=lambda e: (e.x - self.x) ** 2 + (e.y - self.y) ** 2 - e.radius ** 2, default=None)
        if not target:
            return self.aim, False
        if self.boss in self.enemies and math.hypot(target.x - self.x, target.y - self.y) > 80:
            target = self.boss
        elif self.villain and math.hypot(self.villain.x - self.x, self.villain.y - self.y) < 230:
            target = self.villain  # 가까이 온 빌런을 먼저 노린다
        elif self.final and math.hypot(self.final.x - self.x, self.final.y - self.y) < 230 and math.hypot(target.x - self.x, target.y - self.y) > 70:
            target = self.final  # 기말 보스는 과제 포위와 함께 오므로, 바로 옆 과제가 없을 때만 먼저 노린다
        aim = target.x - self.x, target.y - self.y + 8
        return aim, math.hypot(*aim) < 250 + target.radius

    @property
    def reload_time(self):
        return 1.05 / (1 + .25 * self.perks[11])

    def summon(self, dt):
        self.spawn -= dt
        if self.won or self.warning > 0 or self.spawn > 0 or len(self.enemies) >= MAX_ENEMIES:
            return
        t = min(self.stage, 120)
        self.spawn = (1.15 - t * .0045) / self.crowd * (5 if self.boss else .5 if self.exam else 1)
        kinds = ["book"] * 10 + ["clock"] * (2 if t > 28 else 0) + ["ghost"] * (2 if t > 58 else 0)
        tough = self.tough * (1 + t / 100)
        for _ in range(2 + int(t / 45)):
            self.add_enemy(random.choice(kinds), tough)
        if self.stage >= self.next_tome and not self.boss:
            self.next_tome += 8
            wanted = [i for i in range(5) if not self.licensed(i)]
            if wanted:
                self.add_enemy("tome", tough, random.choice(wanted))
                self.hint("tome")

    def add_enemy(self, kind, tough, cert=None):
        a = random.uniform(0, math.tau)
        self.enemies.append(Enemy(kind, self.x + math.cos(a) * 375, self.y + math.sin(a) * 250, tough, cert))
        if not self.boss:
            self.met[self.course] += 1

    def move_enemies(self, dt):
        sticky = {e for zx, zy, zr, *_ in self.zones for e in self.near(zx, zy, zr)}  # 지난 프레임 칸으로 충분하다
        self.grid = grid = {}  # 40픽셀 칸마다 적을 나눠 담아 가까운 적만 비교한다
        px, py = self.x, self.y
        drag = max(0, 1 - 9 * dt)
        for e in self.enemies:
            dx, dy = px - e.x, py - e.y
            dist = math.hypot(dx, dy) or 1
            if dist > 480 and e.kind != "boss":  # 너무 멀어지면 반대편 화면 밖으로 옮긴다
                e.x, e.y = px + dx * .78, py + dy * .78
                continue
            if self.freeze > 0:  # 휴강: 제자리에 멈추고 닿아도 아프지 않다
                e.flash -= dt
                grid.setdefault((int(e.x // 40), int(e.y // 40)), []).append(e)
                continue
            dx /= dist
            dy /= dist
            e.flash -= dt
            e.orb -= dt
            e.phase += dt * 7
            push = e.speed
            if e.kind not in ("book", "tome"):
                push = getattr(self, "think_" + e.kind)(e, dt, dx, dy, dist)
            if e in sticky:
                push *= .45  # 끈끈이 메모 위에서는 느려진다
            e.x += (dx * push + e.kx) * dt
            e.y += (dy * push + e.ky) * dt
            if self.boss:
                e.x, e.y = self.fence(e.x, e.y, e.radius * .5)
            e.kx *= drag
            e.ky *= drag
            if dist < e.radius + 7:
                self.wound()
            grid.setdefault((int(e.x // 40), int(e.y // 40)), []).append(e)
        for group in grid.values() if self.freeze <= 0 else ():  # 겹친 적끼리 살짝 밀어낸다
            for a, b in zip(group, group[1:]):
                dx, dy = b.x - a.x, b.y - a.y
                if dx * dx + dy * dy < 300 and a.kind != "boss" != b.kind:
                    f = 26 * dt / (math.hypot(dx, dy) or 1)
                    a.x -= dx * f
                    a.y -= dy * f
                    b.x += dx * f
                    b.y += dy * f

    def think_clock(self, e, dt, dx, dy, dist):
        """알람시계: 다가오다가 멈칫한 뒤 직선으로 돌진한다."""
        e.clock -= dt
        if e.mode == 0:
            if e.clock < 0 and dist < 170:
                e.mode, e.clock, e.vx, e.vy = 1, .6, dx, dy
            return e.speed
        if e.mode == 1:
            if e.clock < 0:
                e.mode, e.clock = 2, .55
            return 0
        e.x += e.vx * 270 * dt
        e.y += e.vy * 270 * dt
        if e.clock < 0:
            e.mode, e.clock = 0, random.uniform(1.6, 2.6)
        return 0

    def think_ghost(self, e, dt, dx, dy, dist):
        """시험지 유령: 거리를 두고 빨간 펜을 쏜다."""
        e.clock -= dt
        if e.clock < 0 and dist < 260:
            e.clock = 2.8
            self.bullets.append([e.x, e.y, dx * 125, dy * 125, 4])
        return e.speed if dist > 165 else -e.speed * .6 if dist < 125 else 0

    def think_villain(self, e, dt, dx, dy, dist):
        """중간 보스. 난이도마다 다르고, 체력이 반 아래면 더 자주 공격한다.
        조별과제 빌런: 과제 뭉치 부채꼴, 졸개 과제 떠넘기기 / 마감 악마: 시곗바늘 원형 탄막, 멈칫한 뒤 돌진
        면접관: 조준 연사 두 번, 압박 질문 유령 부르기"""
        e.clock -= dt  # 잠수 타기까지 남은 시간
        e.vx -= dt  # 다음 공격까지 남은 시간
        if e.mode == -1:  # 마감 악마 돌진 중
            e.x += math.cos(e.aim) * 260 * dt
            e.y += math.sin(e.aim) * 260 * dt
            if e.vx <= 0:
                e.mode, e.vx = 0, 1.0
            return 0
        if e.vx > 0:
            return 0 if e.mode == -2 else e.speed
        if e.mode == -2:  # 멈칫이 끝나면 그때 주인공 쪽으로 돌진
            e.mode, e.vx, e.aim, self.shake = -1, .7, math.atan2(dy, dx), 4
            return 0
        gap, base, line = (1.5 if e.hp < e.full / 2 else 2.2), math.atan2(dy, dx), VILLAINS[self.mode][1]
        e.mode += 1
        if self.mode == 1 and e.mode % 2 == 0:
            e.mode, e.vx = -2, .6
            self.numbers.append([e.x, e.y - 52, 1.2, line, CORAL, True])
            self.audio.cue("warn")
            return 0
        if self.mode == 1:
            n = 16 if gap < 2 else 12
            self.fire(e, [base + i * math.tau / n for i in range(n)], 100)
            self.audio.cue("laser")
        elif self.mode == 0 and e.mode % 2 or self.mode == 2 and e.mode % 3:
            n = (7 if gap < 2 else 5) if self.mode == 0 else 3
            self.fire(e, [base + (i - (n - 1) / 2) * (.22 if self.mode == 0 else .12) for i in range(n)], 120 if self.mode == 0 else 165)
            self.audio.cue("swing")
            gap = gap if self.mode == 0 else .6  # 면접관은 짧게 두 번 쏜 뒤 쉰다
        else:  # 졸개 떠넘기기: 빌런은 과제, 면접관은 압박 질문 유령
            tough = self.tough * (1 + min(self.stage, 120) / 100)
            for i in range(min(4 if self.mode == 0 else 3, MAX_ENEMIES - len(self.enemies))):
                a = base + math.pi + (i - 1.5) * .7
                self.enemies.append(Enemy("book" if self.mode == 0 else "ghost", e.x + math.cos(a) * 36, e.y + math.sin(a) * 36, tough))
            self.numbers.append([e.x, e.y - 52, 1.2, line, CORAL, True])
            self.audio.cue("villain")
        e.vx = gap
        return e.speed

    def fire(self, e, angles, speed):
        self.bullets += [[e.x, e.y - 10, math.cos(a) * speed, math.sin(a) * speed, 4] for a in angles]

    def think_final(self, e, dt, dx, dy, dist):
        """기말 보스. 난이도마다 다르고, 체력이 반 아래면 더 많이·더 자주 쏜다.
        학사경고 성적표: 조금씩 돌아가는 F 도장 고리 연발, 경고장 부채꼴, 과제 떠넘기기
        커피 골렘: 느리지만 단단하다. 멈칫한 뒤 내려찍기(원형 탄막, 화나면 두 겹), 커피 쏟기(넓은 부채꼴)
        불합격 통보: 빈틈 하나만 남긴 원형 탄막, 조준 연사, 압박 유령 부르기"""
        e.clock -= dt  # 사라지기까지 남은 시간
        e.vx -= dt  # 다음 공격까지 남은 시간
        angry, base = e.hp < e.full / 2, math.atan2(dy, dx)
        if e.burst > 0:  # 연발 중에는 천천히 다가온다
            if e.vx <= 0:
                e.burst -= 1
                if self.mode == 0:
                    n = 10 if angry else 8
                    self.fire(e, [base + e.burst * .3 + i * math.tau / n for i in range(n)], 80)
                    e.vx = .4
                else:
                    self.fire(e, [base + random.uniform(-.05, .05)], 200)
                    e.vx = .16
                self.audio.cue("laser")
                if e.burst == 0:
                    e.vx = 1.4 if angry else 2.0
            return e.speed * .4
        if e.vy:  # 커피 골렘이 내려찍으려고 멈칫하는 중
            if e.vx <= 0:
                e.vy, e.vx, self.shake = 0, 2.0 if angry else 2.6, 7
                self.fire(e, [base + i * math.tau / 12 for i in range(12)], 85)
                if angry:  # 한 박자 느린 두 번째 고리가 틈을 메운다
                    self.fire(e, [base + (i + .5) * math.tau / 12 for i in range(12)], 60)
                self.booms.append([e.x, e.y + 20, 0, 30])
                self.audio.cue("boom")
            return 0
        if e.vx > 0:
            return e.speed
        e.mode += 1
        step, gap = e.mode % 3, (1.5 if angry else 2.1)
        if self.mode == 0:
            if step == 1:
                e.burst, gap = 3, 0
            elif step == 2:
                n = 5 if angry else 3
                self.fire(e, [base + (i - (n - 1) / 2) * .22 for i in range(n)], 120)
                self.audio.cue("swing")
            else:
                self.minions(e, "book", 4, base)
        elif self.mode == 1:
            if step == 2:
                n = 7 if angry else 5
                self.fire(e, [base + (i - (n - 1) / 2) * .18 for i in range(n)], 100)
                self.audio.cue("swing")
            else:
                e.vy, gap = 1, .75
                self.numbers.append([e.x, e.y - 56, 1.2, self.rival_name("final", 1), CORAL, True])
                self.audio.cue("warn")
        else:
            if step == 1:
                n, hole = (30 if angry else 26), random.uniform(0, math.tau)
                self.fire(e, [hole + i * math.tau / n for i in range(3, n - 2)], 95)  # 다섯 발 자리만 비워 둔다
                self.audio.cue("laser")
            elif step == 2:
                e.burst, gap = (6 if angry else 4), 0
            else:
                self.minions(e, "ghost", 4 if angry else 3, base)
        e.vx = gap
        return e.speed

    def minions(self, e, kind, count, base):
        """보스가 졸개를 뒤쪽에 내려놓는다."""
        tough = self.tough * (1 + min(self.stage, 120) / 100)
        for i in range(min(count, MAX_ENEMIES - len(self.enemies))):
            a = base + math.pi + (i - (count - 1) / 2) * .7
            self.enemies.append(Enemy(kind, e.x + math.cos(a) * 40, e.y + math.sin(a) * 40, tough))
        self.numbers.append([e.x, e.y - 56, 1.2, self.rival_name(e.kind, 1) if e.kind != "boss" else "재심사 대상입니다", CORAL, True])
        self.audio.cue("villain")

    def judge(self, e):
        """취준생 졸업논문의 심사 단계: 체력이 2/3, 1/3 아래로 떨어질 때마다 한 단계 오르고 탄막을 한 번 걷어 준다."""
        rank = 2 if e.hp < e.full / 3 else 1 if e.hp < e.full * 2 / 3 else 0
        if rank <= e.rank:
            return
        e.rank, e.mode, e.clock = rank, 0, 1.0
        self.bullets.clear()
        self.shake, self.stop = 10, .15
        if rank == 2:
            self.squeeze = 80
        self.say(("", "2차 심사! 논문 폭풍이 몰아친다", "최종 심사! 결투장이 좁아진다")[rank], 2.5)
        self.numbers.append([e.x, e.y - 72, 1.6, ("", "재심사 들어갑니다", "졸업은 아직 멀었어요")[rank], CORAL, True])
        self.audio.cue("warn")

    def think_boss(self, e, dt, dx, dy, dist):
        """졸업논문: 원형 탄막, 조준 부채꼴, 돌진을 번갈아 쓰고 체력이 줄수록 빨라진다. 세기는 난이도별 BOSS_RULES를 따른다.
        취준생은 심사 단계가 오른다. 2차: 돌진 뒤 도는 탄막과 압박 유령 / 3차: 결투장이 좁아지고, 모든 공격에 조준탄이 붙고, 돌진을 두 번 한다."""
        _, ring, fan, fast, pause, rush = BOSS_RULES[self.mode]
        e.clock -= dt
        rage = (1.3 - .3 * e.hp / e.full) if self.mode == 0 else (1.6 - .6 * e.hp / e.full)
        base = math.atan2(dy, dx)
        if self.mode == 2:
            self.judge(e)
        if e.burst > 0:  # 돌진 뒤 도는 탄막 (취준생 2차 심사부터)
            e.aim -= dt
            if e.aim <= 0:
                e.burst, e.aim = e.burst - 1, .2
                self.fire(e, [e.burst * .33 + i * math.tau / 10 for i in range(10)], 115 * fast)
        if e.mode == 3:  # 돌진 중
            e.x += e.vx * rush * dt
            e.y += e.vy * rush * dt
        if e.clock > 0:
            return 0 if e.mode == 2 else e.speed * rage if e.mode != 3 else 0
        if e.mode == 2:
            e.mode, e.clock, e.vx, e.vy = 3, .8, dx, dy
            self.shake = 5
            if e.rank >= 2:
                self.aimed(e, base, fast)
            return 0
        if e.mode == 3 and e.rank >= 1:
            e.burst, e.aim = 7, 0
            if len(self.enemies) < 14:
                self.minions(e, "ghost", 3, base)
            if e.rank >= 2 and e.redo == 0:  # 최종 심사: 한 번 더 돌진
                e.mode, e.clock, e.redo = 2, .45, 1
                self.audio.cue("warn")
                return 0
        e.redo = 0
        e.mode = 0 if e.mode == 3 else e.mode + 1
        e.clock = (1.9 * pause, 1.7 * pause, max(.5, .8 * pause))[e.mode] / rage
        if e.mode == 0:
            angles, speed = [base + i * math.tau / ring for i in range(ring)], 95 * fast
        elif e.mode == 1:
            angles, speed = [base + i * .17 for i in range(-(fan // 2), fan // 2 + 1)], 150 * fast
        else:
            self.audio.cue("warn")
            return 0
        self.bullets += [[e.x, e.y - 20, math.cos(a) * speed, math.sin(a) * speed, 5] for a in angles]
        if e.rank >= 2:
            self.aimed(e, base, fast)
        self.audio.cue("laser")
        return 0

    def aimed(self, e, base, fast):
        """최종 심사: 주인공을 노리는 빠른 다섯 발."""
        self.fire(e, [base + i * .09 for i in range(-2, 3)], 190 * fast)

    def near(self, x, y, reach):
        """(x, y)에서 reach 안에 닿는 적을 칸에서 골라낸다. 보스는 커서 따로 본다."""
        span = int(reach // 40) + 1
        cx, cy = int(x // 40), int(y // 40)
        found = [e for gx in range(cx - span, cx + span + 1) for gy in range(cy - span, cy + span + 1)
                 for e in self.grid.get((gx, gy), ()) if e.kind != "boss"]
        if self.boss:
            found.append(self.boss)
        return [e for e in found if e.hp > 0 and (e.x - x) ** 2 + (e.y - y) ** 2 < (reach + e.radius) ** 2]

    def strike(self, e, damage, kx=0, ky=0):
        """적에게 피해를 준다. 모든 무기가 이 함수 하나를 쓴다."""
        if e.hp <= 0:
            return
        crit = random.random() < .05 + .1 * self.perks[7]
        damage *= random.uniform(.9, 1.1) * (2 if crit else 1)
        e.hp -= damage
        e.flash = .09
        if e.kind != "boss":
            weight = .35 if e.kind == "tome" else .08 if e.kind == "villain" else .05 if e.kind == "final" else 1
            e.kx += kx * weight
            e.ky += ky * weight
        if len(self.numbers) < 40 and self.options.get("numbers", True):
            self.numbers.append([e.x + random.uniform(-6, 6), e.y - e.radius - 6, .55, str(int(damage)), GOLD if crit else CREAM, crit])
        self.burst(e.x, e.y, 3, MINT)
        if e.hp > 0:
            self.audio.cue("hit")
            return
        self.defeat(e)

    def defeat(self, e):
        self.kills += 1
        if not self.boss:
            self.beaten[self.course] += 1
        self.audio.cue("kill")
        self.burst(e.x, e.y, 9, CREAM)
        if e.kind == "boss":
            self.won = True
            self.shake = 12
            self.bullets.clear()
            self.booms += [[e.x + random.uniform(-50, 50), e.y + random.uniform(-60, 50), -i * .09, 46] for i in range(14)]
            self.audio.cue("boom")
            return
        self.booms.append([e.x, e.y, 0, 16])
        if e.kind in ("villain", "final"):
            setattr(self, e.kind, None)
            setattr(self, e.kind + "_down", True)
            self.drops.append([e.x, e.y - 20, "box", 0])
            if e.kind == "final":  # 기말 보스는 상자에 카페인 캔까지 남긴다
                self.drops.append([e.x + 20, e.y - 10, "drink", 0])
            cheer = ("팀플 해방!", "마감 탈출!", "면접 통과!") if e.kind == "villain" else ("학사경고 면제!", "밤샘 성공!", "최종 합격!")
            self.numbers.append([e.x, e.y - 56, 2, cheer[self.mode], GOLD, True])
            self.booms += [[e.x + random.uniform(-30, 30), e.y + random.uniform(-36, 24), -i * .08, 30] for i in range(6)]
            self.stop, self.shake = .12, 10
            self.audio.cue("boom")
        if e.kind == "tome":
            fresh = not self.licensed(e.cert)
            self.certs[e.cert] = min(CERT_GOAL, self.certs[e.cert] + 1 + self.perks[8])
            state = "취득!" if self.licensed(e.cert) else f"{self.certs[e.cert]}/{CERT_GOAL}"
            if fresh:
                self.numbers.append([e.x, e.y - 30, 1.6, f"{CERTS[e.cert]} {state}", GOLD, True])
            self.stop, self.shake = .05, 4
            self.audio.cue("level")
        value = KINDS[e.kind][3]
        if len(self.drops) < 220:
            self.drops.append([e.x, e.y, "gem", value])
        else:
            random.choice(self.drops)[3] += value
        if random.random() < .022:
            self.drops.append([e.x + 8, e.y, "drink", 0])
        # 족보(자석): 보석처럼 정해진 확률로 떨어지고, 직접 주워야 효과가 난다. 필드에는 한 권만
        if not self.jokbo_out and random.random() < JOKBO:
            self.drops.append([e.x - 8, e.y, "jokbo", 0])
            self.jokbo_out = True
            self.hint("jokbo")

    def explode(self, x, y, radius, damage):
        # 폭발로 죽은 적이 다시 폭발하는 연쇄는 다음 프레임으로 넘겨 한꺼번에 몰리지 않게 한다
        self.booms.append([x, y, 0, radius, damage])

    def wound(self):
        if self.safe > 0 or self.won:
            return
        self.safe = 1.0 + .3 * self.perks[2]
        if self.perks[13] and self.shield <= 0:
            self.shield = 24 / self.perks[13]
            self.say("철벽 독서대가 막았다!", 1)
            self.audio.cue("reload")
            return
        self.hp -= 1
        self.hits += 1
        if not self.boss:
            self.hurts[self.course] += 1
        self.shake, self.red, self.stop = 8, 1, .07
        self.audio.cue("hurt")

    def gadgets(self, dt):
        """방어막, 자동 회복, 그리고 볼펜 말고 저절로 공격하는 무기들."""
        self.shield = max(0, self.shield - dt)
        if self.perks[6] and self.hp < self.maxhp:
            self.regen += dt * self.perks[6]
            if self.regen >= 36:
                self.regen = 0
                self.hp += 1
                self.numbers.append([self.x, self.y - 40, 1, "멘탈 회복", MINT, True])
        for key in self.timers:
            self.timers[key] -= dt
        w, P, x, y = self.weapons, self.power * ARMS, self.x, self.y - 8
        aim = math.atan2(self.aim[1], self.aim[0])
        up = lambda lv, n: 1 + .3 * sum(lv >= k for k in n)  # 정해진 레벨마다 피해 30%씩
        if lv := w.get(1):  # 샤프: 조준한 곳으로 길게 관통
            if self.ready(1, 1.2 * (.75 if lv >= 3 else 1)):
                n = 2 if lv >= 5 else 1
                for i in range(n):
                    self.shots.append(Shot(x, y, aim + (i - (n - 1) / 2) * .08, 560, .8, P * 2.2 * up(lv, (2, 4)), "lead", 6 if lv >= 5 else 3))
                self.audio.cue("lead")
        if (lv := w.get(2)) or self.combo(1):  # 연필 / 지우개 연필: 앞쪽 부채꼴
            if self.ready(2, 1.0 if self.combo(1) else 1.3 * (.8 if lv >= 5 else 1)):
                n = 8 if self.combo(1) or lv >= 5 else 6 if lv >= 3 else 4
                damage = P * (1.9 if self.combo(1) else up(lv, (2, 4)))
                for i in range(n):
                    self.shots.append(Shot(x, y, aim + (i / (n - 1) - .5) * .9, 380, .5 if self.combo(1) else .34, damage, "pencil", bounce=2 * self.combo(1)))
                self.audio.cue("pencil")
        if lv := w.get(3):  # 지우개: 적 사이를 튕긴다
            if self.ready(3, 1.6 * (.75 if lv >= 4 else 1)):
                for t in self.nearest(x, y, 260, 2 if lv >= 5 else 1):
                    self.shots.append(Shot(x, y, math.atan2(t.y - y, t.x - x), 420, .8, P * 1.3 * (1.4 if lv >= 2 else 1), "eraser",
                                           bounce=6 if lv >= 5 else 4 if lv >= 3 else 2))
                    self.audio.cue("eraser")
        if self.combo(2) and self.ready(12, 1.0):  # 제도 세트: 주위 한 바퀴 휘두르기
            self.sweep(0, math.tau, 92, P * 2.4)
        if lv := w.get(6):  # 30cm 자: 조준한 쪽 반원
            if self.ready(6, 1.4 * (.75 if lv >= 4 else 1)):
                for a in (aim, aim + math.pi)[:1 + (lv >= 5)]:
                    self.sweep(a, 2.1, 80 if lv >= 3 else 64, P * 1.6 * (1.35 if lv >= 2 else 1) * (1.35 if lv >= 5 else 1))
        self.spin += dt * (4 if self.combo(2) or w.get(4, 0) >= 4 else 3.2)
        orbit = P * (1.8 if self.combo(2) else .9 * (1.4 if w.get(4, 0) >= 2 else 1))
        for ox, oy in self.orbits():  # 컴퍼스
            for e in self.near(ox, oy, 9):
                if e.orb <= 0:
                    e.orb = .35
                    self.strike(e, orbit, (e.x - self.x) * 2, (e.y - self.y) * 2)
                    self.audio.cue("ting")
        if (lv := w.get(5)) or self.combo(3):  # 형광펜 / 형광 메모: 관통 광선
            if self.ready(5, 1.1 if self.combo(3) else 2.2 * (.75 if lv >= 4 else 1)):
                n = 3 if self.combo(3) or lv >= 5 else 2 if lv >= 3 else 1
                self.beams(n, P * (3 if self.combo(3) else 1.5 * (1.4 if lv >= 2 else 1)), self.combo(3))
        if lv := w.get(7):  # 포스트잇: 발밑에 끈끈이
            if self.ready(7, 2.6 * (.75 if lv >= 4 else 1)):
                spots = [(self.x, self.y)] + [(t.x, t.y) for t in self.nearest(self.x, self.y, 200, 1)][:lv >= 5]
                for sx, sy in spots:
                    self.zones.append([sx, sy, 40 if lv >= 3 else 30, 4, 0, P * .6 * (1.5 if lv >= 2 else 1)])
                self.audio.cue("memo")
        if (lv := w.get(8)) or self.combo(4):  # 종이비행기 / 종이 폭격기: 유도
            if self.ready(8, 1.0 if self.combo(4) else 1.6 * (.75 if lv >= 4 else 1)):
                n = 4 if self.combo(4) else 3 if lv >= 5 else 2 if lv >= 3 else 1
                for i in range(n):
                    a = aim + (i - (n - 1) / 2) * .6
                    if self.combo(4):
                        self.shots.append(Shot(x, y, a, 240, 2.5, P * 2.5, "bomber", homing=5, blast=46))
                    else:
                        self.shots.append(Shot(x, y, a, 230, 2.5, P * 1.6 * (1.35 if lv >= 2 else 1), "plane", homing=4))
                self.audio.cue("plane")
        if lv := w.get(9):  # 전공책: 화면 안의 적 위로 떨어진다
            if self.ready(9, 3.0 * (.75 if lv >= 4 else 1)):
                seen = [e for e in self.enemies if abs(e.x - self.x) < W / 2 and abs(e.y - self.y) < H / 2]
                for t in random.sample(seen, min(len(seen), 3 if lv >= 5 else 2 if lv >= 3 else 1)):
                    self.falls.append([t.x, t.y, .55, 54 if lv >= 5 else 44, P * 3 * (1.35 if lv >= 2 else 1)])
        self.tick_effects(dt)

    def ready(self, key, gap):
        """무기 key의 차례가 되었으면 다음 차례를 gap초 뒤로 잡는다."""
        if self.timers[key] > 0:
            return False
        self.timers[key] = gap
        return True

    def nearest(self, x, y, reach, count, skip=()):
        found = [e for e in self.near(x, y, reach) if e not in skip]
        return sorted(found, key=lambda e: (e.x - x) ** 2 + (e.y - y) ** 2)[:count]

    def sweep(self, angle, spread, radius, damage):
        """자 휘두르기: 부채꼴 안의 적을 치고 밀어낸다."""
        self.sweeps.append([self.x, self.y - 6, angle, spread, radius, .18])
        for e in self.near(self.x, self.y, radius):
            a = math.atan2(e.y - self.y, e.x - self.x)
            if abs((a - angle + math.pi) % math.tau - math.pi) <= spread / 2:
                self.strike(e, damage, math.cos(a) * 90, math.sin(a) * 90)
        self.audio.cue("swing")

    def beams(self, count, damage, sticky):
        for target in self.nearest(self.x, self.y, 230, count):
            a = math.atan2(target.y - self.y, target.x - self.x)
            c, s = math.cos(a), math.sin(a)
            self.rays.append([self.x, self.y - 6, self.x + c * 330, self.y - 6 + s * 330, .22])
            for e in self.near(self.x + c * 165, self.y + s * 165, 170):
                along = (e.x - self.x) * c + (e.y - self.y) * s
                if along > 0 and abs((e.y - self.y) * c - (e.x - self.x) * s) < e.radius + 6:
                    self.strike(e, damage, c * 60, s * 60)
            if sticky:  # 형광 메모: 광선이 지나간 자리에 끈끈이
                self.zones.append([self.x + c * 150, self.y + s * 150, 34, 2.5, 0, self.power * .8])
        self.audio.cue("laser")

    def tick_effects(self, dt):
        """끈끈이는 0.5초마다 피해, 책은 떨어지면 폭발, 휘두른 자국은 사라진다."""
        for z in self.zones:
            z[3] -= dt
            z[4] -= dt
            if z[4] <= 0:
                z[4] = .5
                for e in self.near(z[0], z[1], z[2]):
                    self.strike(e, z[5])
        self.zones = [z for z in self.zones if z[3] > 0]
        for f in self.falls:
            f[2] -= dt
            if f[2] <= 0:
                self.explode(f[0], f[1], f[3], f[4])
                self.shake = max(self.shake, 3)
                self.audio.cue("thud")
        self.falls = [f for f in self.falls if f[2] > 0]
        for s in self.sweeps:
            s[5] -= dt
        self.sweeps = [s for s in self.sweeps if s[5] > 0]

    def orbits(self):
        if self.combo(2):
            count, r = 4, 84
        else:
            lv = self.weapons.get(4, 0)
            count, r = (3 if lv >= 5 else 2 if lv >= 3 else 1 if lv else 0), (66 if lv >= 4 else 54)
        return [(self.x + math.cos(self.spin + i * math.tau / count) * r, self.y - 6 + math.sin(self.spin + i * math.tau / count) * r) for i in range(count)]

    def move_shots(self, dt):
        keep = []
        for s in self.shots:
            if s.homing:  # 종이비행기: 가까운 적 쪽으로 조금씩 꺾는다
                target = self.nearest(s.x, s.y, 260, 1)
                if target:
                    speed = math.hypot(s.vx, s.vy)
                    now, want = math.atan2(s.vy, s.vx), math.atan2(target[0].y - s.y, target[0].x - s.x)
                    turn = max(-s.homing * dt, min(s.homing * dt, (want - now + math.pi) % math.tau - math.pi))
                    s.vx, s.vy = math.cos(now + turn) * speed, math.sin(now + turn) * speed
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.life -= dt
            for e in self.near(s.x, s.y, 5):
                if e in s.hit:  # 적 자체를 기억한다 (id 숫자는 죽은 적의 자리를 새 적이 물려받으면 겹친다)
                    continue
                s.hit.add(e)
                if s.blast:
                    self.explode(s.x, s.y, s.blast, s.damage)
                    s.life = 0
                    break
                self.strike(e, s.damage, s.vx * .35, s.vy * .35)
                after = s.bounce and self.nearest(s.x, s.y, 160, 1, s.hit)
                if after:  # 지우개: 다음 적에게 튕겨 간다
                    s.bounce -= 1
                    a, speed = math.atan2(after[0].y - s.y, after[0].x - s.x), math.hypot(s.vx, s.vy)
                    s.vx, s.vy, s.life = math.cos(a) * speed, math.sin(a) * speed, .6
                    break
                s.pierce -= 1
                if s.pierce <= 0:
                    break
            self.hit_prop(s)
            if s.life > 0 and s.pierce > 0:
                keep.append(s)
        self.shots = keep

    def hit_prop(self, shot):
        """자판기는 세 번 맞히면 캔, 가로등은 두 번 맞히면 꺼지면서 가끔 필드 아이템이 나온다. 한 곳에서 한 번뿐."""
        for x, y, name, _ in around(shot.x, shot.y):
            half, top, need = {"vending": (13, 50, 3), "lamp": (7, 62, 2)}.get(name, (0, 0, 0))
            if need and (x, y) not in self.used and (x, y) not in shot.hit and abs(shot.x - x) < half and y - top < shot.y < y:
                shot.hit.add((x, y))  # 무기는 소품을 뚫고 지나가되 한 번만 맞힌다
                hits = self.dents[x, y] = self.dents.get((x, y), 0) + 1
                self.burst(shot.x, shot.y, 4, GOLD)
                self.audio.cue("hit")
                if hits < need:
                    continue
                self.used.add((x, y))
                self.audio.cue("reload")
                if name == "vending":
                    self.drops.append([x, y + 14, "drink", 0])
                    self.numbers.append([x, y - 56, 1.2, "덜컹!", GOLD, True])
                elif random.random() < .4:
                    self.drops.append([x, y + 12, random.choice(list(PICKUPS)), 0])
                    self.numbers.append([x, y - 66, 1.2, "뭔가 떨어졌다!", GOLD, True])
                else:
                    self.drops += [[x + random.uniform(-14, 14), y + random.uniform(4, 20), "gem", 2] for _ in range(3)]

    def use_pickup(self, kind):
        name, about = PICKUPS[kind]
        if kind == "jokbo":  # 지금까지 흘린 경험치를 얼마나 거두는지 보여 준다
            about = f"흘린 경험치 {sum(d[3] for d in self.drops if d[2] == 'gem')}만큼 한 번에 회수"
        self.say(f"{name}! {about}", 1.8)
        self.audio.cue("level")
        if kind == "notice":
            self.freeze = 4
        elif kind == "jokbo":
            self.vacuum = 1.5
        else:
            self.white, self.shake = .3, 10
            self.audio.cue("boom")
            for e in self.enemies:
                if abs(e.x - self.x) < W / 2 + 20 and abs(e.y - self.y) < H / 2 + 20:
                    if e.kind == "boss":
                        self.strike(e, self.power * 8)
                    elif e.hp > 0:
                        e.hp = 0
                        self.defeat(e)

    def campus(self, dt):
        """강의실 출석과 벤치 휴식."""
        self.hall = None
        if self.course < 8 and not self.attended[self.course]:
            want = COURSE_HALL[self.course]
            self.hall = min((b for b in halls_near(self.x, self.y) if b[0] == want),
                            key=lambda b: (door(b)[0] - self.x) ** 2 + (door(b)[1] - self.y) ** 2)
            dx, dy = door(self.hall)
            if abs(dx - self.x) < W / 2 and abs(dy - self.y) < H / 2:
                self.hint("attend")
            if (self.x - dx) ** 2 + ((self.y - dy) * 1.6) ** 2 < 34 ** 2:
                self.attend += dt
                if self.attend >= ATTEND_TIME:
                    self.attended[self.course] = True
                    self.xp += 3 + self.level
                    self.say(f"출석 완료! {COURSES[self.course]} 반 등급 UP", 1.6)
                    self.burst(dx, dy, 24, MINT)
                    self.audio.cue("level")
            else:
                self.attend = max(0, self.attend - dt * .5)
        for x, y, name, _ in around(self.x, self.y):
            if (x, y) not in self.used and (self.x - x) ** 2 + (self.y - y) ** 2 < 140 ** 2:
                if name in ("vending", "lamp"):
                    self.hint("prop")
                elif name == "bench" and self.hp < self.maxhp:
                    self.hint("bench")
        bench = next(((x, y) for x, y, name, _ in around(self.x, self.y)
                      if name == "bench" and (x, y) not in self.used and (self.x - x) ** 2 + (self.y - y) ** 2 < 30 ** 2), None)
        if bench and self.hp < self.maxhp:
            self.rest += dt
            if self.rest >= REST_TIME:
                self.used.add(bench)
                self.hp += 1
                self.rest = 0
                self.numbers.append([self.x, self.y - 40, 1.2, "멘탈 +1", MINT, True])
                self.audio.cue("level")
        else:
            self.rest = 0

    def move_bullets(self, dt):
        for b in self.bullets:
            b[0] += b[2] * dt
            b[1] += b[3] * dt
            b[4] -= dt
            if (b[0] - self.x) ** 2 + (b[1] - self.y + 4) ** 2 < 81:
                b[4] = 0
                self.wound()
        self.bullets = [b for b in self.bullets if b[4] > 0]

    def collect(self, dt):
        """보석은 가까이 가면 끌려오고, 필드 아이템(족보·상자·캔)은 직접 밟아야 먹는다."""
        reach = 2000 if self.vacuum else 58 * (1 + .4 * self.perks[1])
        keep, self.jokbo_out = [], False
        for d in self.drops:
            dx, dy = self.x - d[0], self.y - d[1]
            dist = math.hypot(dx, dy)
            gem = d[2] == "gem"
            if gem and 1 < dist < reach:
                pull = min(1, max(5 * dt, 900 * dt / dist) if self.vacuum else 300 * dt / dist)  # 족보는 멀리 있는 보석도 끝까지 당긴다
                d[0] += dx * pull
                d[1] += dy * pull
            if dist > (12 if gem else 18):
                keep.append(d)
                self.jokbo_out |= d[2] == "jokbo"
            elif d[2] == "gem":
                self.xp += d[3] * (1 + .2 * self.perks[4])
                self.audio.cue("gem")
            elif d[2] == "drink":
                self.caffeine = 6
                self.say("카페인 충전! 연사와 이동 속도 상승", 1.2)
                self.audio.cue("level")
            elif d[2] == "box":
                self.picks.append("box")
            else:
                self.use_pickup(d[2])
        self.drops = keep
        need = self.need
        if self.xp >= need:
            self.xp -= need
            self.level += 1
            self.picks.append("level")
            self.hint("level")

    @property
    def need(self):
        return 3 + 4 * self.level

    def burst(self, x, y, count, color):
        for _ in range(min(count, 260 - len(self.sparks))):
            a, v = random.uniform(0, math.tau), random.uniform(30, 150)
            self.sparks.append([x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(.15, .4), color])

    def age_effects(self, dt):
        for s in self.sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[4] -= dt
        for n in self.numbers:
            n[1] -= 26 * dt
            n[2] -= dt
        for r in self.rays:
            r[4] -= dt
        for b in list(self.booms):
            b[2] += dt
            if len(b) == 5:  # 피해가 있는 폭발은 한 번만 터진다
                damage = b.pop()
                self.shake = max(self.shake, 3)
                self.audio.cue("boom")
                for e in self.near(b[0], b[1], b[3]):
                    self.strike(e, damage, (e.x - b[0]) * 5, (e.y - b[1]) * 5)
        self.sparks = [s for s in self.sparks if s[4] > 0]
        self.numbers = [n for n in self.numbers if n[2] > 0]
        self.rays = [r for r in self.rays if r[4] > 0]
        self.booms = [b for b in self.booms if b[2] < .4]
        self.tip_time -= dt
        if self.tip_time <= 0 and self.tip_queue:
            self.tip, self.tip_time = self.tip_queue.pop(0), 5

    # ---------- 그리기 ----------
    def draw(self, screen):
        shake = self.shake if self.options.get("shake", True) else 0
        ox = W // 2 - round(self.x + random.uniform(-1, 1) * shake)
        oy = H // 2 + 8 - round(self.y + random.uniform(-1, 1) * shake)
        ground = sprite("ground")
        gw, gh = ground.get_size()
        screen.blits([(ground, (x, y)) for x in range(ox % gw - gw, W, gw) for y in range(oy % gh - gh, H, gh)], False)
        self.draw_ground_marks(screen, ox, oy)
        lamps = self.draw_bodies(screen, ox, oy)
        self.draw_light(screen, ox, oy, lamps)
        self.draw_glow(screen, ox, oy)

    def draw_ground_marks(self, screen, ox, oy):
        """바닥에 붙는 것: 끈끈이 메모 장판과 책이 떨어질 자리."""
        for x, y, r, life, *_ in self.zones:
            pg.draw.ellipse(screen, (120, 110, 50) if life > .6 or int(life * 10) % 2 else (70, 70, 50), (x + ox - r, y + oy - r * .6, 2 * r, 1.2 * r), 2)
            memo = sprite("memo")
            screen.blit(memo, (x + ox - 8, y + oy - 7))
        for x, y, t, r, _ in self.falls:
            pg.draw.ellipse(screen, CORAL, (x + ox - r * (1 - t), y + oy - r * .6 * (1 - t), 2 * r * (1 - t) + 1, 1.2 * r * (1 - t) + 1), 1)

    def draw_bodies(self, screen, ox, oy):
        """건물, 소품, 적, 주인공을 발끝 높이 순서로 그려 앞뒤가 맞게 한다."""
        shadows, bodies, lamps, labels = [], [], [], []
        for bx in range((-ox - 260) // BLOCK_W, (W - ox) // BLOCK_W + 1):
            for by in range((-oy - 240) // BLOCK_H, (H - oy) // BLOCK_H + 1):
                kind, x, y, w, h = hall_at(bx, by)
                foot = y + h * .78
                behind = x < self.x < x + w and y < self.y - 10 and self.y < foot  # 주인공이 건물에 가려지면 비쳐 보이게
                name = f"hall{kind}"
                bodies.append((foot, faded(name, 120) if behind else sprite(name), (x + ox, y + oy), None))
                labels.append((" ".join(HALLS[kind]), x + ox + w // 2, y + oy + h - 18))
                lamps.append((x + ox + w // 2, y + oy + h // 2, 130))
        for cx in range(-ox // CELL - 1, (W - ox) // CELL + 1):
            for cy in range(-oy // CELL, (H - oy) // CELL + 2):
                for x, y, name, label in props_in(cx, cy):
                    image = faded(name, 255) if (x, y) in self.used else sprite(name)
                    w, h = image.get_size()
                    if abs(self.x - x) < w / 2 + 6 and y - h < self.y < y:  # 소품도 지나갈 수 있으니, 뒤에 선 주인공이 가려지지 않게 비친다
                        image = faded(name, 120)
                    bodies.append((y, image, (x + ox - image.get_width() // 2, y + oy - image.get_height()), label))
                    shadows.append((shadow(image.get_width() // 2 + 8), (x + ox - image.get_width() // 4 - 4, y + oy - 6)))
                    if name == "lamp" and (x, y) not in self.used:
                        lamps.append((x + ox, y + oy - 58, 92))
        for e in self.enemies:
            x, y = e.x + ox, e.y + oy
            if -70 < x < W + 70 and -90 < y < H + 90:
                image = frames(self.look(e))[int(e.phase) % 4][e.flash > 0]
                shaking = e.mode == (2 if e.kind == "boss" else 1) and e.kind in ("clock", "boss") or e.kind == "final" and e.vy
                jitter = random.randint(-2, 2) if shaking else 0
                bodies.append((e.y + e.radius, image, (x - image.get_width() // 2 + jitter, y - image.get_height() // 2), None))
                shadows.append((shadow(e.radius * 2), (x - e.radius, y + e.radius)))
        if self.safe <= 0 or int(self.safe * 14) % 2 or self.won:
            pose = (1, 2, 3, 2)[int(self.time * 10) % 4] if self.moving else 0
            bodies.append((self.y + 14, runner(self.mode, pose, self.left, self.red > .7), (self.x + ox - 20, self.y + oy - 30), None))
        shadows.append((shadow(22), (self.x + ox - 11, self.y + oy + 10)))
        screen.blits(shadows, False)
        for _, image, pos, label in sorted(bodies, key=lambda b: b[0]):
            screen.blit(image, pos)
            if label:
                text(screen, label, pos[0] + image.get_width() // 2, pos[1] - 12, GOLD, align=.5, shadow=True)
        for label, x, y in labels:  # 건물 이름은 앞을 지나는 것들에 가리지 않게 맨 위에
            text(screen, label, x, y, GOLD, align=.5, shadow=True)
        return lamps

    def draw_light(self, screen, ox, oy, lamps):
        """어두운 밤 위에 빛을 더한 지도를 만들고, 화면에 곱해서 한 번에 조명을 준다."""
        self.lightmap.fill(AMBIENT[self.year - 1])
        spots = [(light(210, (150, 160, 140)), (self.x + ox - 210, self.y + oy - 216))]
        spots += [(light(r, (190, 140, 60) if r < 100 else (105, 95, 70)), (x - r, y - r * 2 // 3)) for x, y, r in lamps]
        spots += [(light(60, (90, 160, 130)), (b[0] + ox - 60, b[1] + oy - 60)) for b in self.booms[:12] if b[3] > 20]
        self.lightmap.blits([(image, pos, None, pg.BLEND_RGB_ADD) for image, pos in spots], False)
        screen.blit(self.lightmap, (0, 0), special_flags=pg.BLEND_RGB_MULT)

    def draw_glow(self, screen, ox, oy):
        """스스로 빛나서 어둠의 영향을 받지 않는 것들."""
        for x, y, kind, value in self.drops:
            image = sprite("star" if value >= 5 else kind)
            screen.blit(image, (x + ox - image.get_width() // 2, y + oy - image.get_height() // 2 + math.sin(self.time * 5 + x) * 2))
        for e in self.enemies:
            if e.kind == "clock" and e.mode == 1:
                pg.draw.line(screen, CORAL, (e.x + ox, e.y + oy), (e.x + ox + e.vx * 150, e.y + oy + e.vy * 150))
            elif e.kind == "tome":
                text(screen, CERTS[e.cert], e.x + ox, e.y + oy - 36, GOLD, align=.5, shadow=True)
                pg.draw.rect(screen, NAVY, (e.x + ox - 16, e.y + oy + 20, 32, 4))
                pg.draw.rect(screen, GOLD, (e.x + ox - 15, e.y + oy + 21, 30 * e.hp / e.full, 2))
        for x, y, t, radius, *_ in self.booms:
            if t >= 0:
                screen.blit(cloud(radius)[min(7, int(t * 20))], (x + ox - radius - 4, y + oy - radius - 4))
        for x1, y1, x2, y2, life in self.rays:
            start, end = (x1 + ox, y1 + oy), (x2 + ox, y2 + oy)
            pg.draw.line(screen, GOLD, start, end, max(1, int(life * 36)))
            pg.draw.line(screen, CREAM, start, end, max(1, int(life * 14)))
        for x, y in self.orbits():
            image = turned("compass", int(-math.degrees(self.spin) * 3 / 15) * 15 % 360)
            screen.blit(image, (x + ox - image.get_width() // 2, y + oy - image.get_height() // 2))
        for s in self.shots:
            x, y = s.x + ox, s.y + oy
            if s.image in ("pen", "fpen"):
                pg.draw.line(screen, GOLD if s.image == "fpen" else MINT, (x, y), (x - s.vx * .045, y - s.vy * .045), 2)
            image = turned(s.image, round(-math.degrees(math.atan2(s.vy, s.vx)) / 6) * 6 % 360)
            screen.blit(image, (x - image.get_width() // 2, y - image.get_height() // 2))
        for x, y, angle, spread, r, life in self.sweeps:  # 자를 휘두른 자국
            box = (x + ox - r, y + oy - r, 2 * r, 2 * r)
            pg.draw.arc(screen, CREAM, box, -angle - spread / 2, -angle + spread / 2, max(1, int(life * 30)))
        for x, y, t, r, _ in self.falls:  # 떨어지는 전공책
            image = sprite("falling")
            screen.blit(image, (x + ox - 12, y + oy - 12 - t * 220))
        for x, y, *_ in self.bullets:
            pg.draw.circle(screen, CORAL, (x + ox, y + oy), 5)
            pg.draw.circle(screen, CREAM, (x + ox, y + oy), 2)
        for x, y, _, _, life, color in self.sparks:
            size = 3 if life > .2 else 2
            screen.fill(color, (x + ox, y + oy, size, size))
        for x, y, _, value, color, bold in self.numbers:
            text(screen, value, int(x) + ox, int(y) + oy, color, bold=bold, align=.5, shadow=True)
        if self.perks[13] and self.shield <= 0:
            pg.draw.circle(screen, MINT, (self.x + ox, self.y + oy - 6), 25, 1)
        if self.rest:
            self.ring(screen, self.x + ox, self.y + oy - 46, self.rest / REST_TIME, MINT)
        if self.hall:
            self.draw_lecture(screen, ox, oy)
        if self.reloading > 0:
            pg.draw.rect(screen, NAVY, (self.x + ox - 17, self.y + oy - 40, 34, 5))
            pg.draw.rect(screen, GOLD, (self.x + ox - 16, self.y + oy - 39, 32 * (1 - self.reloading / self.reload_time), 3))
        if self.red > 0:
            pg.draw.rect(screen, CORAL, (0, 0, W, H), int(self.red * 8) + 1)
        if self.arena and not self.won:
            self.draw_arena(screen, ox, oy)
        if self.freeze > 0:  # 휴강: 화면이 차갑게 멈춘다
            screen.blit(tint((175, 205, 235)), (0, 0), special_flags=pg.BLEND_RGB_MULT)
        if self.white > 0:
            screen.blit(shade(int(self.white / .3 * 200), CREAM), (0, 0))

    def draw_arena(self, screen, ox, oy):
        """결투장 울타리: 민트색 점선이 천천히 돈다."""
        ax, ay, r = self.arena[0] + ox, self.arena[1] + oy, self.arena_r
        color = CORAL if self.warning > 0 else MINT
        outside = shade(120).copy()  # 결투장 밖은 어둡게
        pg.draw.circle(outside, (0, 0, 0, 0), (ax, ay), r)
        screen.blit(outside, (0, 0))
        for i in range(36):
            a = i * math.tau / 36 + self.time * .4
            pg.draw.arc(screen, color, (ax - r, ay - r, 2 * r, 2 * r), a, a + .1, 3)

    def ring(self, screen, x, y, part, color):
        pg.draw.circle(screen, NAVY, (x, y), 7)
        pg.draw.arc(screen, color, (x - 7, y - 7, 14, 14), math.pi / 2, math.pi / 2 + math.tau * part, 3)

    def draw_lecture(self, screen, ox, oy):
        """이번 과목 강의실의 출석 구역. 화면 밖이면 가장자리에 화살표를 띄운다."""
        dx, dy = door(self.hall)
        x, y = dx + ox, dy + oy
        name = HALLS[self.hall[0]][0]
        if -10 < x < W + 10 and -10 < y < H + 10:
            pulse = 2 * math.sin(self.time * 6)
            pg.draw.ellipse(screen, MINT, (x - 34 - pulse, y - 21 - pulse * .6, 68 + 2 * pulse, 42 + 1.2 * pulse), 2)
            pg.draw.arc(screen, GOLD, (x - 30, y - 18, 60, 36), math.pi / 2, math.pi / 2 + math.tau * self.attend / ATTEND_TIME, 4)
            text(screen, f"출석 {self.attend / ATTEND_TIME:.0%}" if self.attend else "여기서 출석", x, y + 22, MINT, bold=True, align=.5, shadow=True)
            return
        cx, cy = W / 2, 200  # 위아래 HUD를 피한 가운데
        a = math.atan2(y - cy, x - cx)
        t = min((W / 2 - 22) / max(1e-6, abs(math.cos(a))), 110 / max(1e-6, abs(math.sin(a))))
        px, py = cx + math.cos(a) * t, cy + math.sin(a) * t
        tip = [(px + math.cos(a + s) * r, py + math.sin(a + s) * r) for s, r in ((0, 11), (2.5, 9), (-2.5, 9))]
        pg.draw.polygon(screen, MINT, tip)
        pg.draw.polygon(screen, NAVY, tip, 1)
        meters = math.hypot(x - cx, y - cy) // 10
        label = f"{name} {meters:.0f}m"
        tw = font(12, False).size(label)[0] / 2 + 16  # 글자가 화살표에 겹치지 않을 만큼 안쪽으로
        text(screen, label, px - math.cos(a) * tw, py - math.sin(a) * 22 - 6, MINT, align=.5, shadow=True)

    def banner(self, screen, title, about):
        """화면 가운데를 가로지르는 경고 띠."""
        y = 116
        screen.blit(shade(170), (0, y), (0, y, W, 58))
        for edge in (y, y + 56):
            pg.draw.rect(screen, CORAL, (0, edge, W, 2))
        if int(self.time * 6) % 2:
            for x in (W // 2 - 150, W // 2 + 150 - 32):
                screen.blit(sprite("warn"), (x, y + 12))
        text(screen, title, W // 2, y + 6, CORAL, 24, True, .5, True)
        text(screen, about, W // 2, y + 36, CREAM, align=.5, shadow=True)

    def draw_hud(self, screen, auto, autolevel=False):
        for rect in ((0, 14, 164, 66), (W - 150, 14, 150, 60), (0, H - 76, 128, 76)):  # 글자가 적과 겹쳐도 읽히게
            screen.blit(shade(120), rect, rect)
        pg.draw.rect(screen, NAVY, (0, 0, W, 14))
        pg.draw.rect(screen, "#2a8f78", (0, 1, int(W * min(1, self.xp / self.need)), 11))
        text(screen, f"Lv {self.level}", W // 2, 0, bold=True, align=.5, shadow=True)
        gap = min(22, 150 // self.maxhp)  # 하트가 많아지면 겹쳐서 보여 준다
        for i in range(self.maxhp):
            screen.blit(sprite("heart" if i < self.hp else "noheart"), (6 + i * gap, 19))
        for i in range(self.magazine):
            pg.draw.rect(screen, GOLD if i < self.ammo and self.reloading <= 0 else LINE, (8 + i * 6, 43, 4, 9))
        for i, w in enumerate(list(self.weapons) + [None] * (SLOTS - len(self.weapons))):  # 무기 칸
            box = (6 + i * 23, 56, 21, 21)
            panel(screen, box, NAVY, GOLD if w is not None and (w >= len(WEAPONS) or self.weapons[w] == MAX_LEVEL) else LINE)
            if w is not None:
                screen.blit(mini(w, 17), (box[0] + 2, box[1] + 2))
        if self.caffeine:
            text(screen, f"카페인 {self.caffeine:.0f}초", 100, 60, MINT, shadow=True)
        for kind, rival in (("villain", self.villain), ("final", self.final)):
            if rival:
                left = "잠수까지" if kind == "villain" else "사라지기까지"
                text(screen, f"{self.rival_name(kind)} · {left} {max(0, rival.clock):.0f}초", W // 2, 20, CORAL, bold=True, align=.5, shadow=True)
                panel(screen, (220, 35, 200, 9), NAVY)
                pg.draw.rect(screen, CORAL, (222, 37, 196 * max(0, rival.hp) / rival.full, 5))
        if self.course >= 8:
            rank = f" · {self.boss.rank + 1}차 심사" if self.boss and self.mode == 2 else ""
            text(screen, f"최종 심사 · 졸업논문{rank}", W // 2, 20, CORAL, bold=True, align=.5, shadow=True)
            if self.boss:
                panel(screen, (170, 35, 300, 9), NAVY)
                pg.draw.rect(screen, CORAL, (172, 37, 296 * max(0, self.boss.hp) / self.boss.full, 5))
        else:
            left = (8 * COURSE_TIME - self.stage) * self.pace
            text(screen, f"{int(left) // 60}:{int(left) % 60:02}", W - 8, 18, size=24, bold=True, align=1, shadow=True)
            text(screen, f"{self.year}학년 {self.course % 2 + 1}학기 · {COURSES[min(7, self.course)]}", W - 8, 45, DIM, align=1, shadow=True)
        text(screen, f"평점 {self.gpa:.2f}   처치 {self.kills}", W - 8, 58, MINT, align=1, shadow=True)
        for i, name in enumerate(CERTS):
            text(screen, ("★ " if self.licensed(i) else "☆ ") + name, 8, H - 16 - 14 * (4 - i), GOLD if self.licensed(i) else DIM, shadow=True)
        state = lambda on: "켜짐" if on else "꺼짐"
        text(screen, f"F 자동 조준 {state(auto)} · L 자동 레벨업 {state(autolevel)} · R 장전 · P 정지", W - 8, H - 16, DIM, align=1, shadow=True)
        if self.notice_time > 0:
            text(screen, self.notice, W // 2, 78, CREAM, bold=True, align=.5, shadow=True)
        if self.warning > 0:
            about = ("졸업논문이 다가온다 · 결투장을 벗어날 수 없다", "졸업논문이 다가온다 · 결투장을 벗어날 수 없다",
                     "취준생의 졸업논문은 세 번 심사한다 · 끝까지 버텨라")[self.mode]
            self.banner(screen, "경고! 최종 심사", about)
        elif self.exams and 0 < (self.exams[0][0] - self.stage) * self.pace < 2.5 and self.course < 8:
            kind = "villain" if self.exams[0][1] == EXAMS[0][1] else "final"
            self.banner(screen, f"{self.exams[0][1]}!", f"{self.rival_name(kind)} 등장 · 과제가 사방에서 몰려온다")
        if self.exam:
            text(screen, f"{self.exam[0]} {self.exam[1] - self.time:.0f}초", W // 2, 94, CORAL, bold=True, align=.5, shadow=True)
        if self.freeze > 0:
            text(screen, f"휴강 {self.freeze:.0f}초", W // 2, 94 + 14 * bool(self.exam), MINT, bold=True, align=.5, shadow=True)
        if self.tip_time > 0:  # 도움말: 왼쪽 아래 자격증 목록과 겹치지 않게
            width = font(12, False).size(self.tip)[0] + 52
            box = pg.Rect(max(136, W // 2 - width // 2), H - 66, width, 26)
            panel(screen, box, NAVY, GOLD)
            text(screen, "TIP", box.x + 8, box.y + 6, GOLD, bold=True)
            text(screen, self.tip, box.x + 40, box.y + 6)
