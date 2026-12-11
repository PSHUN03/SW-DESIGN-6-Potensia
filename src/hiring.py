"""취업: 이벤트 카드 → 지원할 회사 고르기 → 서류 발표 → 면접(4종) → 연봉 협상 → 입사."""
import math
import random

import pygame as pg
from data import CERTS, COMPANIES, COURSES, EVENTS, GIFT, INTERVIEWS, MODES, PRESSURE, QUESTIONS, SALARY, TIERS, WEAPONS, WELFARE
from ui import CORAL, CREAM, DIM, GOLD, H, LINE, MINT, NAVY, PANEL, PANEL2, W, cell, font, panel, shade, sprite, text

MAX_APPLY = 5
ANSWER_TIME = 10  # 인성 면접 답변 시간
REVEAL = 1.1  # 서류 결과가 한 곳씩 나오는 간격(초)
SLOT_STOP = (1.0, 1.6, 2.2)  # 연봉 슬롯이 저절로 멈추는 시각


def stamp_image(label, color):
    """도장: 글자를 두꺼운 테두리로 감싸 살짝 기울인다."""
    word = font(24, True).render(label, False, color)
    box = pg.Surface((word.get_width() + 20, word.get_height() + 10), pg.SRCALPHA)
    pg.draw.rect(box, color, box.get_rect(), 3, border_radius=6)
    box.blit(word, (10, 5))
    return pg.transform.rotate(box, 12)


class Hiring:
    def __init__(self, game):
        self.game, self.run = game, game.battle
        self.phase, self.clock = "event", 0
        self.tab = self.focus = 0
        self.chosen, self.docs, self.offers = [], {}, []
        self.employer = self.event = None
        self.deck = random.sample(EVENTS, 3)
        self.doc_bonus = self.talk_bonus = self.extra_time = 0
        self.bits, self.shake = [], 0  # 색종이, 화면 흔들림
        game.audio.music("hire")

    # ---------- 합격 확률 ----------
    def required(self, i):
        """필수 조건 목록: (충족 여부, 설명)"""
        _, _, cert, course, _, tool = COMPANIES[i]
        _, gpa, point, *_ = TIERS[i // 6]
        run = self.run
        rows = [(run.gpa >= gpa, f"평점 {run.gpa:.2f} / {gpa:.1f} 이상"),
                (run.licensed(cert), f"{CERTS[cert]} 취득"),
                (run.course_point(course) >= point, f"{COURSES[course]} {run.course_point(course):.1f} / {point:.1f} 이상")]
        if i < 6:
            rows.append((run.weapon_level(tool) > 0, f"{WEAPONS[tool][0]} 보유"))
        return rows

    def preferred(self, i):
        _, _, _, _, course, tool = COMPANIES[i]
        need = 3 if i < 6 else 2
        return [(self.run.weapon_level(tool) >= need, f"{WEAPONS[tool][0]} Lv {need} 이상"),
                (self.run.course_point(course) >= 3.5, f"{COURSES[course]} B+ 이상")]

    def doc_chance(self, i):
        must, plus = self.required(i), self.preferred(i)
        ready = .75 * sum(ok for ok, _ in must) / len(must) + .25 * sum(ok for ok, _ in plus) / 2
        _, _, _, base, span, _ = TIERS[i // 6]
        bonus = MODES[self.run.mode][5] + .03 * self.run.perks[9] - (0 if self.run.won else .1) + self.doc_bonus
        return max(.02, min(.95, base * ready + span * ready ** 2 + bonus))

    def interview_chance(self, i, bonus=0):
        calm = max(0, self.run.hp) / self.run.maxhp
        return max(.05, min(.95, TIERS[i // 6][5] + .2 * self.run.gpa / 4.5 + .1 * calm + bonus + self.talk_bonus))

    # ---------- 연출 ----------
    def burst(self, x, y, count=40):
        for _ in range(count):
            a, v = random.uniform(0, math.tau), random.uniform(60, 260)
            self.bits.append([x, y, math.cos(a) * v, math.sin(a) * v - 120, random.uniform(.8, 1.6), random.choice((MINT, GOLD, CREAM, CORAL))])

    def cheer(self, passed, x, y):
        """합격이면 색종이와 팡파르, 떨어지면 둔한 소리."""
        if passed:
            self.burst(x, y)
            self.shake = .25
            self.game.audio.cue("fanfare")
        else:
            self.game.audio.cue("buzz")

    # ---------- 진행 ----------
    def go(self, phase):
        self.phase, self.clock = phase, 0

    def pick_event(self, n):
        if self.event is not None:
            return
        self.event = self.deck[n]
        _, _, kind, size = self.event
        if kind in ("doc", "all"):
            self.doc_bonus += size
        if kind in ("talk", "all"):
            self.talk_bonus += size
        if kind == "time":
            self.extra_time += size
        self.clock = 0  # 뒤집히는 연출을 처음부터
        self.cheer(size > 0, 160 + n * 160, 170)

    def toggle(self, i):
        self.focus = i % 6
        if i in self.chosen:
            self.chosen.remove(i)
        elif len(self.chosen) < MAX_APPLY:
            self.chosen.append(i)

    def submit(self):
        if self.chosen:
            self.chosen.sort()
            self.docs = {i: random.random() < self.doc_chance(i) for i in self.chosen}
            self.waiting = [i for i in self.chosen if self.docs[i]]
            self.quiz = random.sample(QUESTIONS, len(QUESTIONS))
            self.heard = 0
            self.go("docs")

    def next_interview(self):
        if not self.waiting:
            self.go("offers")
            return
        kind = self.waiting[0] % 3
        if kind == 0:  # 인성 면접: 두 답 중 하나
            question, good, bad = self.quiz.pop()
            self.question, self.good = question, good
            self.options = random.sample((good, bad), 2)
        elif kind == 1:  # 압박 면접: 움직이는 바늘을 초록 칸에서 멈춘다
            self.questions, self.hits, self.wait, self.advanced = random.sample(PRESSURE, 3), [], 0, 0
            self.new_zone()
        else:  # 인적성 검사: 빠른 계산 다섯 문제
            self.sums, self.right = [self.make_sum() for _ in range(5)], 0
        self.go(("interview", "pressure", "aptitude")[kind])

    @property
    def limit(self):
        return (10, 4, 10)[self.waiting[0] % 3] + self.extra_time

    def judge(self, bonus, note):
        """면접 결과: bonus만큼 합격률이 바뀐 채로 합격을 굴린다."""
        i = self.waiting[0]
        self.bonus, self.note = bonus, note
        self.passed = random.random() < self.interview_chance(i, bonus)
        if self.passed:
            self.offers.append(i)
        self.cheer(self.passed, W // 2, 200)
        self.go("verdict")

    def score_test(self, score, note):
        """미니게임 점수(0~1)를 합격률 -15%p ~ +15%p로 바꾼다."""
        self.judge(-.15 + .3 * score, note)

    def answer(self, choice):
        """인성 면접. choice가 None이면 시간 초과."""
        if choice is None:
            self.judge(-.2, "시간 초과")
        else:
            good = self.options[choice] == self.good
            self.judge(.15 if good else -.15, "좋은 답변" if good else "아쉬운 답변")

    def new_zone(self):
        n = len(self.hits)
        self.zone = random.uniform(.25, .75), (.24, .18, .13)[n]
        self.start = self.clock

    def press(self):
        """압박 면접: 지금 바늘이 초록 칸 안이면 침착하게 대답한 것."""
        if self.wait > 0 or len(self.hits) == 3:
            return
        center, width = self.zone
        hit = abs(self.needle - center) < width / 2
        self.hits.append(hit)
        self.wait = .55
        self.game.audio.cue("gem" if hit else "hurt")
        if not hit:
            self.shake = .2

    @property
    def needle(self):
        speed = 2.2 + .7 * len(self.hits)
        return (math.sin((self.clock - self.start) * speed) + 1) / 2

    @staticmethod
    def make_sum():
        a, b = random.randint(12, 89), random.randint(3, 19)
        if random.random() < .5:
            value, label = a + b, f"{a} + {b}"
        else:
            a %= 20
            value, label = (a + 3) * b, f"{a + 3} × {b}"
        wrong = value + random.choice((-10, -2, -1, 1, 2, 10))
        options = random.sample((value, wrong), 2)
        return label, options, options.index(value)

    def solve(self, n):
        label, options, answer = self.sums[0]
        good = n == answer
        self.right += good
        self.game.audio.cue("gem" if good else "hurt")
        if not good:
            self.shake = .15
        self.sums.pop(0)
        if not self.sums:
            self.score_test(self.right / 5, f"5문제 중 {self.right}문제 정답")

    def after_verdict(self):
        self.waiting.pop(0)
        self.next_interview()

    def join(self, i):
        """입사할 회사를 고르면 연봉 협상 슬롯이 돈다. 학점이 높을수록 좋은 칸에 멈추기 쉽다."""
        self.employer = i
        lucky = self.run.gpa / 4.5 * .9
        self.reels = [min(3, int(random.random() * 4 + lucky)) for _ in range(3)]
        self.stopped = 0
        self.go("salary")

    def stop_reel(self):
        if self.stopped < 3:
            self.stopped += 1
            self.game.audio.cue("level")
            if self.stopped == 3:
                self.cheer(True, W // 2, 160)
                if self.reels == [3, 3, 3]:
                    self.burst(W // 2, 120, 120)

    def sign(self):
        """연봉 슬롯이 멈추면 점수에 더하고 사원증을 받는다."""
        if self.stopped < 3:
            return
        salary, welfare, gift = self.reels
        extra = 400 * salary + 300 * gift + 200 * welfare + (1500 if self.reels == [3, 3, 3] else 0)
        self.game.finish_run(self.employer, extra)
        if self.employer < 6:  # 앞의 여섯 곳이 대기업
            self.game.unlock("big")
        if self.reels == [3, 3, 3]:
            self.game.unlock("jackpot")
        self.game.audio.music("win")
        self.go("joined")

    def update(self, dt):
        self.clock += dt
        self.shake = max(0, self.shake - dt)
        for b in self.bits:
            b[0] += b[2] * dt
            b[1] += b[3] * dt
            b[3] += 420 * dt
            b[4] -= dt
        self.bits = [b for b in self.bits if b[4] > 0]
        if self.phase == "docs":
            shown = min(len(self.chosen), int(self.clock / REVEAL))
            if shown > self.heard:
                self.heard = shown
                i = self.chosen[shown - 1]
                self.cheer(self.docs[i], W // 2 - len(self.chosen) * 61 + (shown - 1) * 122 + 61, 170)
        elif self.phase == "interview" and self.clock > self.limit:
            self.answer(None)
        elif self.phase == "pressure":
            self.wait = max(0, self.wait - dt)
            if len(self.hits) == 3 and self.wait == 0:
                self.score_test(sum(self.hits) / 3, f"압박 질문 3개 중 {sum(self.hits)}개 침착하게")
            elif self.wait == 0 and len(self.hits) < 3 and self.advanced != len(self.hits):
                self.advanced = len(self.hits)
                self.new_zone()
            elif self.clock - self.start > self.limit and not self.wait:
                self.hits.append(False)  # 너무 오래 망설임
                self.wait = .55
        elif self.phase == "aptitude" and self.clock > self.limit:
            self.score_test(self.right / 5, f"시간 초과 · {self.right}문제 정답")
        elif self.phase == "salary":
            while self.stopped < 3 and self.clock > SLOT_STOP[self.stopped]:
                self.stop_reel()

    def key(self, key):
        """마우스 없이 회사 목록을 움직이는 키. 나머지 키는 버튼이 직접 처리한다."""
        if self.phase != "select":
            return
        if key in (pg.K_UP, pg.K_DOWN):
            self.focus = (self.focus + (1 if key == pg.K_DOWN else -1)) % 6
        elif key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
            self.tab = (self.tab + (-1 if key == pg.K_LEFT else 1)) % 3
        elif key == pg.K_SPACE:
            self.toggle(self.tab * 6 + self.focus)

    # ---------- 그리기 ----------
    def draw(self, screen):
        getattr(self, "draw_" + self.phase)(screen)
        for x, y, _, _, life, color in self.bits:
            screen.fill(color, (x, y, 3, 4 if life > .5 else 2))
        if self.shake:
            screen.scroll(random.randint(-3, 3), random.randint(-2, 2))

    def draw_event(self, screen):
        screen.blit(sprite("interview"), (0, 0))
        screen.blit(shade(190), (0, 0))
        text(screen, "취업 시즌 시작!", W // 2, 26, GOLD, 24, True, .5, True)
        text(screen, "운명의 카드 한 장을 고르세요 (1 · 2 · 3)", W // 2, 58, DIM, align=.5)
        for n, (name, story, kind, size) in enumerate(self.deck):
            rect = pg.Rect(W // 2 - 240 + n * 164, 86, 152, 190)
            picked = self.event is not None and self.deck[n] == self.event
            flip = min(1, self.clock * 4) if picked else 1  # 뒤집힐 때 폭이 줄었다 늘어난다
            width = max(2, int(rect.w * abs(1 - 2 * flip))) if picked else rect.w
            face = picked and flip >= .5
            card = pg.Rect(0, 0, width, rect.h)
            card.center = rect.center
            if not face:
                panel(screen, card, PANEL2 if card.collidepoint(self.game.mouse) else PANEL, GOLD if self.event is None else LINE)
                if width > 60:
                    screen.blit(sprite("mascot"), (card.centerx - 48, card.y + 30))
                    text(screen, f"{n + 1}", card.centerx, card.bottom - 34, GOLD, 24, True, .5)
                if self.event is None:
                    self.game.hotspot(rect, lambda n=n: self.pick_event(n), pg.K_1 + n)
                continue
            good = size > 0
            panel(screen, card, PANEL2, MINT if good else CORAL)
            text(screen, "행운" if good else "위기", card.centerx, card.y + 14, MINT if good else CORAL, bold=True, align=.5)
            text(screen, name, card.centerx, card.y + 44, CREAM, bold=True, align=.5)
            for k, line in enumerate(self.wrap(story, 132)):
                text(screen, line, card.centerx, card.y + 76 + k * 15, DIM, align=.5)
            effect = {"doc": "서류 합격률", "talk": "면접 합격률", "all": "서류·면접 합격률"}.get(kind)
            label = f"{effect} {size * 100:+.0f}%p" if effect else f"면접 게임 시간 +{size}초"
            text(screen, label, card.centerx, card.bottom - 34, GOLD if good else CORAL, bold=True, align=.5)
        if self.event is not None and self.clock > .4:
            self.game.button((220, 296, 200, 28), "지원하러 가기 (Enter)", lambda: self.go("select"), pg.K_RETURN, chosen=True)

    @staticmethod
    def wrap(value, width):
        lines = [""]
        for word in value.split(" "):
            test = f"{lines[-1]} {word}".strip()
            if lines[-1] and font(12, False).size(test)[0] > width:
                lines.append(word)
            else:
                lines[-1] = test
        return lines

    def draw_select(self, screen):
        button = self.game.button
        screen.fill(NAVY)
        text(screen, "어디에 지원할까?", 14, 8, size=24, bold=True)
        text(screen, f"최대 {MAX_APPLY}곳 · 조건을 많이 채운 회사일수록 유리", 226, 18, DIM)
        text(screen, f"{len(self.chosen)} / {MAX_APPLY}곳", W - 14, 18, MINT, bold=True, align=1)
        for t, row in enumerate(TIERS):
            button((14 + t * 100, 40, 96, 20), row[0], lambda t=t: setattr(self, "tab", t), chosen=t == self.tab)
        if self.event:
            text(screen, f"이벤트: {self.event[0]}", W - 14, 44, MINT if self.event[3] > 0 else CORAL, align=1)
        for j in range(6):
            i = self.tab * 6 + j
            rect = pg.Rect(14, 64 + j * 43, 296, 41)
            if rect.collidepoint(self.game.mouse) and self.game.mouse_moved:
                self.focus = j
            panel(screen, rect, PANEL2 if j == self.focus else PANEL, MINT if i in self.chosen else LINE)
            self.logo(screen, i, 17, rect.y - 1)
            text(screen, COMPANIES[i][0], 66, rect.y + 6, bold=True)
            text(screen, f"{COMPANIES[i][1]} · {INTERVIEWS[i % 3]}", 66, rect.y + 22, DIM)
            text(screen, f"서류 {self.doc_chance(i):.0%}", 302, rect.y + 6, GOLD, align=1)
            if i in self.chosen:
                text(screen, "지원", 302, rect.y + 22, MINT, bold=True, align=1)
            self.game.hotspot(rect, lambda i=i: self.toggle(i))
        i = self.tab * 6 + self.focus
        panel(screen, (320, 64, 306, 212))
        text(screen, COMPANIES[i][0], 332, 72, size=24, bold=True)
        text(screen, f"{TIERS[self.tab][0]} · {COMPANIES[i][1]} · {INTERVIEWS[i % 3]}", 332, 101, DIM)
        y = 122
        for title, rows in (("필수 조건", self.required(i)), ("우대 조건", self.preferred(i))):
            text(screen, title, 332, y, GOLD, bold=True)
            for ok, label in rows:
                y += 16
                text(screen, "충족" if ok else "부족", 332, y, MINT if ok else CORAL)
                text(screen, label, 366, y, CREAM if ok else DIM)
            y += 22
        text(screen, f"서류 {self.doc_chance(i):.0%}   면접 {self.interview_chance(i):.0%} + 면접 결과", 332, 256, CREAM)
        if not self.run.won:
            text(screen, "졸업논문을 통과하지 못해 서류 -10%", 332, 282, CORAL)
        button((320, 300, 306, 26), f"{len(self.chosen)}곳에 지원서 내기 (Enter)", self.submit, pg.K_RETURN, chosen=bool(self.chosen))
        text(screen, "클릭 또는 방향키와 Space로 선택 · 게임 속 회사는 모두 가상입니다", 14, 336, DIM)

    def logo(self, screen, i, x, y):
        screen.blit(cell("companies", i, 44, 6), (x, y))

    def draw_docs(self, screen):
        screen.fill(NAVY)
        text(screen, "서류 전형 결과", W // 2, 54, size=24, bold=True, align=.5)
        left = W // 2 - len(self.chosen) * 61
        for n, i in enumerate(self.chosen):
            x, age = left + n * 122, self.clock - (n + 1) * REVEAL
            shown, ok = age >= 0, self.docs[i]
            color = (MINT if ok else CORAL) if shown else LINE
            panel(screen, (x + 3, 100, 116, 140), PANEL2 if shown and ok else PANEL, color)
            self.logo(screen, i, x + 39, 114)
            text(screen, COMPANIES[i][0], x + 61, 164, align=.5)
            text(screen, TIERS[i // 6][0], x + 61, 182, DIM, align=.5)
            if not shown:
                text(screen, "심사 중" + "." * (int(self.clock * 3) % 4), x + 61, 210, DIM, align=.5)
                continue
            image = stamp_image("합격" if ok else "불합격", MINT if ok else CORAL)
            grow = max(1, 2.4 - age * 10)  # 크게 내려오다 쾅 하고 멈춘다
            image = pg.transform.scale_by(image, grow) if grow > 1 else image
            screen.blit(image, image.get_rect(center=(x + 61, 224)))
        if 0 < self.heard:  # 휴대폰 문자 알림이 위에서 내려온다
            i = self.chosen[self.heard - 1]
            age = self.clock - self.heard * REVEAL
            y = int(-40 + min(1, age * 5) * 46)
            panel(screen, (W // 2 - 170, y, 340, 34), "#1d2b44", MINT if self.docs[i] else LINE)
            text(screen, "[문자] " + COMPANIES[i][0], W // 2 - 160, y + 4, DIM)
            text(screen, "서류 전형에 합격하셨습니다! 면접 일정을 안내드립니다." if self.docs[i] else "아쉽게도 이번 서류 전형에는...", W // 2 - 160, y + 18, CREAM if self.docs[i] else DIM)
        if self.clock > (len(self.chosen) + .6) * REVEAL:
            count = len(self.waiting)
            text(screen, f"{count}곳에서 면접 연락이 왔다!" if count else "이번에는 연락이 오지 않았다.", W // 2, 258, GOLD, align=.5)
            self.game.button((220, 290, 200, 28), "계속 (Enter)", self.next_interview, pg.K_RETURN, chosen=True)

    def draw_room(self, screen):
        i = self.waiting[0]
        screen.blit(sprite("interview"), (0, 0))
        panel(screen, (10, 10, 210, 48))
        self.logo(screen, i, 13, 12)
        text(screen, COMPANIES[i][0], 62, 18, bold=True)
        text(screen, f"{TIERS[i // 6][0]} · {INTERVIEWS[i % 3]}", 62, 35, DIM)
        panel(screen, (30, 252, 580, 100))
        return i

    def timer(self, screen, used):
        left = 1 - used / self.limit
        pg.draw.rect(screen, LINE, (40, 344, 560, 4))
        pg.draw.rect(screen, MINT if left > .3 else CORAL, (40, 344, 560 * max(0, left), 4))

    def draw_interview(self, screen):
        self.draw_room(screen)
        text(screen, self.question, W // 2, 264, GOLD, bold=True, align=.5)
        for n, option in enumerate(self.options):
            self.game.button((40 + n * 284, 290, 276, 34), f"{n + 1}. {option}", lambda n=n: self.answer(n), pg.K_1 + n)
        self.timer(screen, self.clock)

    def draw_pressure(self, screen):
        self.draw_room(screen)
        n = min(2, len(self.hits))
        text(screen, f"면접관: \"{self.questions[n]}\"", W // 2, 260, CORAL, bold=True, align=.5)
        text(screen, "바늘이 초록 칸에 올 때 Space 또는 클릭! 침착하게 대답하세요", W // 2, 278, DIM, align=.5)
        bar = pg.Rect(60, 300, 520, 18)
        panel(screen, bar, NAVY, LINE)
        center, width = self.zone
        pg.draw.rect(screen, "#2a8f78", (bar.x + bar.w * (center - width / 2), bar.y + 2, bar.w * width, bar.h - 4))
        x = bar.x + bar.w * self.needle
        pg.draw.line(screen, CREAM, (x, bar.y - 4), (x, bar.bottom + 4), 3)
        for k in range(3):
            done = k < len(self.hits)
            color = (MINT if self.hits[k] else CORAL) if done else LINE
            pg.draw.circle(screen, color, (W // 2 - 24 + k * 24, 332), 6, 0 if done else 1)
        if self.wait and self.hits:
            text(screen, "침착한 대답!" if self.hits[-1] else "당황했다...", x, 282, MINT if self.hits[-1] else CORAL, bold=True, align=.5)
        self.game.hotspot((0, 0, W, H), self.press, pg.K_SPACE)
        self.timer(screen, self.clock - self.start)

    def draw_aptitude(self, screen):
        self.draw_room(screen)
        label, options, _ = self.sums[0]
        text(screen, f"인적성 {6 - len(self.sums)} / 5 · 빠르게 계산하세요", W // 2, 258, DIM, align=.5)
        text(screen, f"{label} = ?", W // 2, 274, GOLD, 24, True, .5)
        for n, value in enumerate(options):
            self.game.button((150 + n * 180, 306, 160, 28), f"{n + 1}. {value}", lambda n=n: self.solve(n), pg.K_1 + n)
        self.timer(screen, self.clock)

    def draw_verdict(self, screen):
        i = self.draw_room(screen)
        text(screen, "함께 일하고 싶습니다!" if self.passed else "아쉽지만 이번에는 어렵겠습니다.", W // 2, 262, MINT if self.passed else CORAL, 24, True, .5)
        text(screen, f"{self.note} {self.bonus * 100:+.0f}%p · 최종 면접 합격률 {self.interview_chance(i, self.bonus):.0%}", W // 2, 296, DIM, align=.5)
        image = stamp_image("최종 합격" if self.passed else "불합격", MINT if self.passed else CORAL)
        grow = max(1, 2.4 - self.clock * 10)
        image = pg.transform.scale_by(image, grow) if grow > 1 else image
        screen.blit(image, image.get_rect(center=(W - 120, 120)))
        self.game.button((220, 318, 200, 24), "계속 (Enter)", self.after_verdict, pg.K_RETURN, chosen=True)

    def draw_offers(self, screen):
        screen.blit(sprite("interview" if self.offers else "lost"), (0, 0))
        screen.blit(shade(170), (0, 0))
        text(screen, "합격! 어디로 갈까?" if self.offers else "다음 공채에서 다시 만나요", W // 2, 40, size=24, bold=True, align=.5)
        for n, i in enumerate(self.offers):
            y = 90 + n * 46
            self.game.button((170, y, 300, 42), f"{n + 1}. {COMPANIES[i][0]} · {TIERS[i // 6][0]}", lambda i=i: self.join(i), pg.K_1 + n)
            self.logo(screen, i, 174, y - 1)
        if self.offers:
            text(screen, "회사를 고르면 연봉 협상이 시작된다", W // 2, 70, DIM, align=.5)
        else:
            tip = min(range(18), key=lambda i: (sum(not ok for ok, _ in self.required(i)), -i))
            short = [label for ok, label in self.required(tip) if not ok]
            text(screen, f"가장 가까웠던 회사는 {COMPANIES[tip][0]}", W // 2, 130, GOLD, align=.5)
            text(screen, "부족했던 점: " + short[0] if short else "조건은 모두 채웠다. 면접 운만 있으면 된다!", W // 2, 152, align=.5)
            self.game.button((220, 290, 200, 28), "다시 도전 (Enter)", self.game.home, pg.K_RETURN, chosen=True)

    def reel_values(self):
        tier = self.employer // 6
        return ([f"{v:,}만 원" for v in SALARY[tier]], list(WELFARE), [f"{v:,}만 원" for v in GIFT])

    def draw_salary(self, screen):
        screen.blit(sprite("interview"), (0, 0))
        screen.blit(shade(200), (0, 0))
        i = self.employer
        text(screen, "연봉 협상!", W // 2, 22, GOLD, 24, True, .5, True)
        text(screen, f"{COMPANIES[i][0]} 인사팀과 마주 앉았다 · Space로 릴 멈추기", W // 2, 54, DIM, align=.5)
        for k, (title, values) in enumerate(zip(("연봉", "복지", "입사 축하금"), self.reel_values())):
            rect = pg.Rect(W // 2 - 270 + k * 184, 86, 172, 150)
            stopped = k < self.stopped
            panel(screen, rect, PANEL2 if stopped else PANEL, GOLD if stopped else LINE)
            text(screen, title, rect.centerx, rect.y + 10, DIM, align=.5)
            if stopped:
                best = self.reels[k] == 3
                text(screen, values[self.reels[k]], rect.centerx, rect.y + 64, GOLD if best else MINT, 24, True, .5)
                if best:
                    text(screen, "최고!", rect.centerx, rect.y + 104, GOLD, bold=True, align=.5)
                continue
            roll = self.clock * 14 + k * 3  # 칸이 빠르게 돌아간다
            screen.set_clip(rect.inflate(-10, -36).move(0, 12))
            for j in (-1, 0, 1):
                text(screen, values[(int(roll) + j) % 4], rect.centerx, rect.y + 64 + (j - roll % 1) * 34, CREAM, 24, True, .5)
            screen.set_clip(None)
        if self.stopped == 3:
            jackpot = self.reels == [3, 3, 3]
            text(screen, "잭팟! 꿈의 직장!" if jackpot else "협상 성공!", W // 2, 252, GOLD if jackpot else MINT, 24, True, .5, True)
            self.game.button((220, 296, 200, 28), "계약서에 서명 (Enter)", self.sign, pg.K_RETURN, chosen=True)
        else:
            self.game.hotspot((0, 0, W, H), self.stop_reel, pg.K_SPACE)

    def draw_joined(self, screen):
        i = self.employer
        screen.blit(sprite("win"), (0, 0))
        for n in range(60):  # 흩날리는 색종이
            screen.fill((MINT, GOLD, CREAM, CORAL)[n % 4], ((n * 131 + self.clock * 12) % W, (n * 53 + self.clock * (34 + n % 29)) % H, 3, 4))
        text(screen, "취업 성공!", 24, 18, size=48, bold=True, shadow=True)
        panel(screen, (24, 84, 250, 176))
        pg.draw.rect(screen, MINT, (25, 85, 248, 18), border_radius=3)
        text(screen, "사 원 증", 149, 87, NAVY, bold=True, align=.5)
        self.logo(screen, i, 34, 112)
        text(screen, COMPANIES[i][0], 86, 112, bold=True)
        text(screen, f"{TIERS[i // 6][0]} · {COMPANIES[i][1]}", 86, 128, DIM)
        salary, welfare, gift = (values[k] for values, k in zip(self.reel_values(), self.reels))
        text(screen, f"연봉 {salary} · {welfare}", 86, 144, MINT)
        run = self.run
        for n, (name, value) in enumerate((("평균 학점", f"{run.gpa:.2f}"), ("자격증", f"{sum(map(run.licensed, range(5)))}개"), ("입사 축하금", gift), ("최종 점수", f"{self.game.score:,}점"))):
            text(screen, name, 38, 168 + n * 18, DIM)
            text(screen, value, 260, 168 + n * 18, GOLD if n == 3 else CREAM, bold=n == 3, align=1)
        if self.game.new_best:
            text(screen, "최고 기록 달성!", 149, 243, MINT, bold=True, align=.5)
        self.game.button((24, 270, 250, 28), "처음으로 (Enter)", self.game.home, pg.K_RETURN, chosen=True)
