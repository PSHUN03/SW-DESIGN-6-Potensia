"""웹(브라우저) 실행용 시작 파일. pygbag가 이 폴더를 WebAssembly로 묶는다.
게임 코드는 potensia.py(제출용과 같은 한 파일)를 그대로 쓰고, 브라우저에 맞춰 세 가지만 바꾼다.
1. 한 프레임마다 asyncio로 브라우저에 차례를 넘긴다 (안 그러면 페이지가 멈춘다).
2. 그림·글꼴을 메모리 대신 임시 파일에서 읽는다 (브라우저판 pygame의 제약).
3. 휴대폰: 화면을 누른 채 끌면 그 방향으로 걷는 가상 조이스틱, 조준·발사는 자동."""
import asyncio
import base64
import math

import pygame as pg

import potensia


def asset_file(name, made={}):
    """브라우저판 pygame은 메모리(BytesIO)에서 그림을 못 읽어서, 내장 데이터를 임시 파일로 풀어 경로를 준다."""
    if name not in made:
        path = f"/tmp/potensia_{name}"
        with open(path, "wb") as f:
            f.write(base64.b64decode(potensia.ART[name]))
        made[name] = path
    return made[name]


potensia.asset = asset_file

# 바닥(512×512)은 투명한 곳이 없는데 투명도 계산을 하며 그려서 브라우저에서 특히 느리다. 불투명 그림으로 바꿔 준다.
_sprite = potensia.sprite


@potensia.lru_cache(None)
def sprite(name):
    image = _sprite(name)
    return image.convert() if name == "ground" else image


potensia.sprite = sprite

# 브라우저에서는 SCALED 창이 화면 배율(예: 125%)을 잘못 계산해 클릭 위치가 어긋난다.
# 그래서 640×360 그대로 그리고, 확대는 웹 페이지(캔버스 CSS)가 맡게 한다.
_set_mode = pg.display.set_mode
pg.display.set_mode = lambda size, flags=0, *a, **k: _set_mode(size, 0)


class Stick:
    """터치 조이스틱: 처음 누른 곳이 중심, 손가락을 끈 방향으로 WASD가 눌린 것처럼 만든다."""
    DEAD, RADIUS = 10, 46

    def __init__(self):
        self.used = False  # 터치를 한 번이라도 쓰면 휴대폰으로 보고 자동 조준을 켠다
        self.start = self.now = None

    def event(self, e, size):
        if e.type not in (pg.FINGERDOWN, pg.FINGERMOTION, pg.FINGERUP):
            return
        self.used = True
        pos = (e.x * size[0], e.y * size[1])
        if e.type == pg.FINGERDOWN:
            self.start = self.now = pos
        elif e.type == pg.FINGERMOTION and self.start:
            self.now = pos
        else:
            self.start = self.now = None

    def keys(self):
        if not self.start:
            return set()
        dx, dy = self.now[0] - self.start[0], self.now[1] - self.start[1]
        if math.hypot(dx, dy) < self.DEAD:
            return set()
        angle, held = math.atan2(dy, dx), set()
        if math.cos(angle) > .38:
            held.add(pg.K_d)
        if math.cos(angle) < -.38:
            held.add(pg.K_a)
        if math.sin(angle) > .38:
            held.add(pg.K_s)
        if math.sin(angle) < -.38:
            held.add(pg.K_w)
        return held

    def draw(self, screen):
        if not self.start:
            return
        sx, sy = self.start
        dx, dy = self.now[0] - sx, self.now[1] - sy
        d = math.hypot(dx, dy)
        if d > self.RADIUS:
            dx, dy = dx / d * self.RADIUS, dy / d * self.RADIUS
        pg.draw.circle(screen, (98, 224, 180), (sx, sy), self.RADIUS, 2)
        pg.draw.circle(screen, (98, 224, 180), (sx + dx, sy + dy), 14)


class Keys:
    """진짜 키보드 상태 + 조이스틱이 누른 키."""

    def __init__(self, real, extra):
        self.real, self.extra = real, extra

    def __getitem__(self, key):
        return key in self.extra or self.real[key]


stick = Stick()
_get_pressed = pg.key.get_pressed
pg.key.get_pressed = lambda: Keys(_get_pressed(), stick.keys())


async def main():
    game = potensia.Game()
    clock = pg.time.Clock()
    while True:
        dt = min(.034, clock.tick(60) / 1000)
        old, game.mouse = game.mouse, pg.mouse.get_pos()
        game.mouse_moved = old != game.mouse
        for e in pg.event.get():
            stick.event(e, game.screen.get_size())
            if e.type == pg.WINDOWFOCUSLOST:  # 휴대폰에서 화면을 누를 때마다 정지되지 않게
                continue
            game.event(e)
        if stick.used and game.state == "play" and not game.auto:
            game.auto = True  # 휴대폰: 조준과 발사는 자동
        game.update(dt)
        game.draw()
        if game.state == "play":
            stick.draw(game.screen)
        pg.display.flip()
        await asyncio.sleep(0)  # 브라우저에 차례를 넘김


asyncio.run(main())
