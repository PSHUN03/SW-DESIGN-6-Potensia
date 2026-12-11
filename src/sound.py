"""파일 없이 계산만으로 효과음과 배경 음악을 만든다."""
import math
import random
from array import array

import pygame as pg

RATE = 22050
SONGS = ("title", "battle", "boss", "hire", "win", "lost")  # 배경 음악 (나머지는 효과음)


def tone(note, seconds, volume, shape):
    """note는 피아노 건반 번호(60이 도). 0이면 쉼표."""
    count = int(RATE * seconds)
    if not note:
        return [0] * count
    step = 440 * 2 ** ((note - 69) / 12) / RATE
    out = []
    for i in range(count):
        phase = i * step % 1
        wave = (1 if phase < .25 else -.34) if shape == "square" else 4 * abs(phase - .5) - 1
        out.append(int(volume * wave * min(1, i / 60, (count - i) / 200) * math.exp(-2.2 * i / count)))
    return out


def sweep(start, end, seconds, volume, noise):
    """높이가 미끄러지는 소리. noise가 1에 가까울수록 '칙', 0이면 '뿅'."""
    count, phase, out = int(RATE * seconds), 0, []
    rng = random.Random(7)
    for i in range(count):
        f = i / count
        phase += (start + (end - start) * f) / RATE
        wave = (1 - noise) * math.sin(math.tau * phase) + noise * rng.uniform(-1, 1)
        out.append(int(volume * wave * min(1, i / 30) * (1 - f) ** 2))
    return out


def song(beat, lead, bass, drums=""):
    """16분음표 단위로 멜로디, 베이스(4칸마다 바뀜), 드럼(k 킥, s 스네어, h 하이햇)을 겹친다."""
    size = int(RATE * beat)
    cache, out = {}, array("h")
    hits = {"k": sweep(150, 40, beat * .9, 7000, .05), "s": sweep(220, 120, beat * .8, 3600, .8), "h": sweep(900, 900, beat * .3, 1300, 1)}
    for i, note in enumerate(lead):
        low = bass[i // 4 % len(bass)] + (12 if i % 4 == 2 else 0)
        kick = drums[i % len(drums)] if drums else "."
        key = note, low, kick
        if key not in cache:
            mix = [a + b for a, b in zip(tone(note, beat, 2300, "square"), tone(low, beat, 4200, "triangle"))]
            for j, v in enumerate(hits.get(kick, ())[:size]):
                mix[j] += v
            cache[key] = array("h", mix)
        out.extend(cache[key])
    return out


class Audio:
    def __init__(self):
        self.muted, self.track, self.clips, self.last = False, None, {}, {}
        self.sfx = self.loud = 1.0  # 효과음, 음악 크기 (설정 화면에서 바꾼다)
        if not pg.mixer.get_init():
            return  # 소리 장치가 없는 컴퓨터에서도 게임은 실행된다
        pg.mixer.set_num_channels(20)
        pg.mixer.set_reserved(1)
        a = [69, 0, 72, 76, 0, 74, 72, 0, 69, 0, 67, 69, 0, 64, 67, 0]
        b = [65, 0, 69, 72, 0, 71, 69, 0, 67, 0, 71, 74, 76, 74, 71, 67]
        hot = [76, 75, 76, 0, 72, 0, 69, 72, 77, 76, 77, 0, 74, 0, 71, 68]
        pcm = {
            "title": song(.17, [69, 0, 0, 76, 0, 0, 74, 72, 67, 0, 0, 74, 0, 0, 72, 71] * 2, [45, 45, 43, 43, 41, 41, 40, 40]),
            "battle": song(.107, a + a + b + a, [45, 45, 43, 43, 41, 41, 43, 40], "k.h.s.h.k.k.s.hh"),
            "boss": song(.094, hot + hot[::-1] + hot + a, [45, 45, 46, 46, 41, 41, 44, 44], "k.hks.hkk.hks.ss"),
            "hire": song(.2, [60, 0, 64, 0, 67, 0, 64, 0, 62, 0, 65, 0, 69, 0, 67, 0], [48, 45, 41, 43]),
            "win": song(.13, [72, 76, 79, 84, 0, 83, 84, 0, 81, 84, 86, 88, 0, 86, 84, 79], [48, 53, 55, 48], "k.h.s.h."),
            "lost": song(.26, [69, 0, 67, 64, 0, 62, 60, 0], [45, 41]),
            "shot": sweep(900, 300, .07, 3000, .35), "hit": sweep(320, 120, .06, 4200, .5),
            "kill": sweep(500, 60, .12, 5200, .55), "boom": sweep(120, 30, .35, 11000, .5),
            "hurt": sweep(300, 50, .3, 11000, .3), "gem": sweep(1100, 1700, .05, 1500, 0),
            "reload": sweep(500, 900, .09, 2600, .4), "laser": sweep(1600, 200, .2, 4200, .12),
            "warn": sweep(420, 420, .35, 5000, .02), "click": sweep(700, 900, .05, 3000, 0),
            "fanfare": tone(72, .07, 5000, "square") + tone(76, .07, 5000, "square") + tone(79, .07, 5000, "square") + tone(84, .1, 5000, "square") + tone(79, .07, 5000, "square") + tone(84, .1, 5000, "square") + tone(88, .35, 5500, "square"),
            "buzz": tone(43, .16, 4200, "square") + tone(40, .3, 4200, "square"),
            # 무기마다 다른 소리: 샤프 심, 연필 부채꼴, 지우개 튕김, 자 휘두르기, 컴퍼스 타격, 메모, 비행기, 책 낙하
            "lead": sweep(1900, 1000, .05, 2400, .15), "pencil": sweep(1400, 600, .07, 2300, .7),
            "eraser": sweep(260, 560, .09, 3600, 0), "swing": sweep(260, 1100, .13, 2800, .85),
            "ting": tone(96, .08, 2000, "triangle"), "memo": sweep(200, 110, .1, 3400, .25),
            "plane": sweep(700, 1100, .16, 1500, .6), "thud": sweep(110, 35, .25, 10000, .25),
            "villain": tone(52, .12, 5200, "square") + tone(51, .12, 5200, "square") + tone(47, .3, 5200, "square"),
            "level": tone(72, .08, 5000, "square") + tone(76, .08, 5000, "square") + tone(79, .08, 5000, "square") + tone(84, .2, 5000, "square"),
        }
        self.clips = {name: pg.mixer.Sound(buffer=array("h", data)) for name, data in pcm.items()}

    def volume(self, sfx, loud):
        self.sfx, self.loud = sfx, loud
        for name, clip in self.clips.items():
            if name not in SONGS:
                clip.set_volume(sfx)
        if self.clips:
            pg.mixer.Channel(0).set_volume(.5 * loud)

    def cue(self, name):
        now = pg.time.get_ticks()
        if self.clips and not self.muted and self.sfx and now - self.last.get(name, -99) > 40:  # 같은 소리가 한꺼번에 겹쳐 찢어지지 않게
            self.last[name] = now
            self.clips[name].play()

    def music(self, name):
        self.track = name
        if self.clips:
            channel = pg.mixer.Channel(0)
            channel.stop()
            if not self.muted:
                channel.play(self.clips[name], loops=-1)
                channel.set_volume(.5 * self.loud)

    def toggle(self):
        self.muted = not self.muted
        if self.clips:
            pg.mixer.stop()
        self.music(self.track)
