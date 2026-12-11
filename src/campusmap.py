"""끝없이 이어지는 캠퍼스: 건물과 소품의 자리. 건물과 소품 모두 지나갈 수 있다 (적이 막혀 몰리지 않게)."""
import random
from functools import lru_cache

from data import HALLS
from ui import sprite

BLOCK_W, BLOCK_H = 640, 480  # 건물 하나가 들어가는 구역
CELL = 160  # 소품을 흩뿌리는 칸
PROPS = ("tree", "tree", "lamp", "lamp", "bench", "sign", "bush", "bush", "bike", "vending", "statue", "pile")


@lru_cache(None)
def hall_at(bx, by):
    """구역 (bx, by)의 건물: (종류, 왼쪽, 위, 너비, 높이).
    가로 3 × 세로 2 구역마다 여섯 건물이 한 번씩 나와서, 어느 건물이든 가까이에 있다."""
    kind = (bx + by // 2 * 2) % 3 + by % 2 * 3
    w, h = sprite(f"hall{kind}").get_size()
    rng = random.Random(bx * 7919 + by * 104729)
    return kind, bx * BLOCK_W + rng.randrange(90, BLOCK_W - 90 - w), by * BLOCK_H + rng.randrange(70, BLOCK_H - 100 - h), w, h


def door(b):
    """건물 앞 출석 구역의 가운데."""
    _, x, y, w, h = b
    return x + w // 2, y + h + 36


def halls_near(x, y, reach=1):
    bx, by = int(x // BLOCK_W), int(y // BLOCK_H)
    return [hall_at(i, j) for i in range(bx - reach, bx + reach + 1) for j in range(by - reach, by + reach + 1)]


@lru_cache(4000)
def props_in(cx, cy):
    """칸마다 항상 같은 자리에 소품을 놓는다: (x, y, 이름, 표지판 글자)."""
    rng, out = random.Random(cx * 7919 + cy * 104729 + 1), []
    for _ in range(2):
        if rng.random() > .55:
            continue
        x, y, name = cx * CELL + rng.randrange(16, CELL - 16), cy * CELL + rng.randrange(30, CELL), rng.choice(PROPS)
        kind, hx, hy, w, h = hall_at(int(x // BLOCK_W), int(y // BLOCK_H))
        if hx - 30 < x < hx + w + 30 and hy - 10 < y < hy + h + 80 or abs(x) < 70 and abs(y) < 70:
            continue  # 건물, 출석 구역, 시작 자리는 비워 둔다
        out.append((x, y, name, HALLS[kind][0] if name == "sign" else None))
    return out


def around(x, y):
    """(x, y)와 가장 가까운 네 칸의 소품."""
    cx, cy = int(x // CELL - .5), int(y // CELL - .5)
    return props_in(cx, cy) + props_in(cx + 1, cy) + props_in(cx, cy + 1) + props_in(cx + 1, cy + 1)

