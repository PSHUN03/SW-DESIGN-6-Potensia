"""색, 글자, 그림처럼 모든 화면이 함께 쓰는 도구."""
from functools import lru_cache

import pygame as pg
from assets import asset

W, H = 640, 360
NAVY, PANEL, PANEL2, LINE = "#0b1220", "#141f33", "#1f3049", "#33496a"
MINT, GOLD, CREAM, CORAL, DIM = "#62e0b4", "#f2c14e", "#f4efdc", "#ff6f6b", "#8fa3bd"


@lru_cache(None)
def font(size, bold):
    return pg.font.Font(asset("Galmuri11-Bold.ttf" if bold else "Galmuri11.ttf"), size)


@lru_cache(1500)
def lettering(value, color, size, bold):
    return font(size, bold).render(value, False, color).convert_alpha()


def text(screen, value, x, y, color=CREAM, size=12, bold=False, align=0.0, shadow=False):
    """align: 0 왼쪽, 0.5 가운데, 1 오른쪽. 갈무리 글꼴은 크기가 12의 배수일 때 또렷하다."""
    image = lettering(value, color, size, bold)
    x -= int(image.get_width() * align)
    if shadow:
        screen.blit(lettering(value, NAVY, size, bold), (x + size // 12, y + size // 12))
    screen.blit(image, (x, y))


def panel(screen, rect, fill=PANEL, border=LINE):
    pg.draw.rect(screen, fill, rect, border_radius=4)
    pg.draw.rect(screen, border, rect, 1, border_radius=4)


@lru_cache(None)
def sprite(name):
    return pg.image.load(asset(name + ".png"), name + ".png").convert_alpha()


@lru_cache(None)
def cell(name, index, size, cols):
    """같은 크기로 늘어놓은 그림판에서 한 칸을 꺼낸다."""
    return sprite(name).subsurface((index % cols * size, index // cols * size, size, size))


@lru_cache(None)
def shade(alpha, color=(7, 12, 24)):
    cover = pg.Surface((W, H), pg.SRCALPHA)
    cover.fill((*pg.Color(color)[:3], alpha))
    return cover
