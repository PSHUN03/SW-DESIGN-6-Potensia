"""제출용 .py를 화면 없이 자동 플레이해서 밸런스와 속도를 잰다. 사용: python test_bot.py [판 수] [화면 저장 폴더]
특정 봇만 잴 때: python test_bot.py 20 - good"""
import importlib.util, math, os, random, statistics as st, sys, time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.dont_write_bytecode = True
os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
FILE = Path(__file__).resolve().parent.parent / "potensia.py"
spec = importlib.util.spec_from_file_location("game", FILE)
game = importlib.util.module_from_spec(spec)
spec.loader.exec_module(game)
game.RECORD = Path(os.environ["TEMP"]) / "potensia_test.json"  # 실제 최고 기록은 건드리지 않는다
pg = game.pg
began = time.perf_counter()
g = game.Game()
print(f"시작 시간 {time.perf_counter() - began:.2f}초")
g.audio.muted = True


def steer(run, bot):
    """idle: 가만히 서서 쏘기만, new: 초보(가까이 와야 피함), good: 미리 피하며 줍기"""
    if bot == "idle":
        return 0, 0
    reach = 60 if bot == "new" else 115
    mx = my = 0
    threats = [(e.x, e.y, e.radius) for e in run.enemies] + ([(b[0] + b[2] * .25, b[1] + b[3] * .25, 0) for b in run.bullets] if bot == "good" else [])
    for x, y, r in threats:
        dx, dy = run.x - x, run.y - y
        d = max(1, math.hypot(dx, dy) - r)
        if d < reach:
            f = (1 - d / reach) / math.hypot(dx, dy or 1)
            mx, my = mx + dx * f - dy * f * .5, my + dy * f + dx * f * .5
    if bot == "good" or math.hypot(mx, my) < .25:
        near = min(run.drops, key=lambda d: (d[0] - run.x) ** 2 + (d[1] - run.y) ** 2, default=None)
        if near:
            dx, dy = near[0] - run.x, near[1] - run.y
            d = math.hypot(dx, dy) or 1
            mx, my = mx + dx / d * .35, my + dy / d * .35
    return mx, my


def play(mode, bot, at=None, look=None):
    run = game.Battle(g.audio, mode)
    g.battle = run
    frame = 0
    while run.hp > 0 and not run.won and run.time < 1000:
        frame += 1
        if frame % 4 == 1:  # 사람의 반응 속도처럼 0.07초마다 판단
            move = steer(run, bot)
        aim, fire = run.auto_aim()
        run.update(1 / 60, move, aim, fire, False)
        while run.picks:
            if run.picks.pop() == "box":
                run.open_box()
                continue
            cards = run.offer()
            if cards:
                run.take(random.choice(cards))
        if at and run.time >= at[0]:
            look(at.pop(0))
    return run


def job_odds(run):
    """서류 합격률이 높은 5곳에 지원하고 답변은 모두 맞혔을 때 취업할 확률"""
    h = game.Hiring(g)
    odds = sorted((h.doc_chance(i) * h.interview_chance(i, .15) for i in range(18)), reverse=True)[:5]
    big = max(h.doc_chance(i) * h.interview_chance(i, .15) for i in range(6))
    return 1 - math.prod(1 - p for p in odds), big


if len(sys.argv) == 3:  # 주요 화면 저장
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    def shot(name, state=None):
        if state:
            g.go(state)
        g.draw()
        pg.image.save(pg.transform.scale(g.screen, (1280, 720)), str(out / f"{name}.png"))

    def look(t):
        g.state = "play"
        shot(f"play{t:03}")
        if t == 60:
            g.pick, g.cards = "level", g.battle.offer()
            shot("cards", "cards")
            shot("pause", "pause")

    shot("title", "title")
    for seed in range(40):
        random.seed(seed)
        run = play(0, "good", [5, 25, 60, 100, 118, 126, 999], look)
        if run.won:
            break
    shot("report", "report")
    g.apply()
    h = g.hiring
    shot("event")
    h.pick_event(0); h.go("select")
    for i in sorted(range(18), key=h.doc_chance)[-5:]:
        h.toggle(i)
    h.tab = 1
    shot("hire")
    while True:
        h.submit()
        if h.waiting:
            break
    h.clock = 2; shot("docs1")
    h.clock = 9; shot("docs2")
    h.next_interview(); shot("interview")
    h.judge(.15, "좋은 답변"); shot("verdict")
    h.offers = [2, 8, 13]; h.go("offers"); shot("offers")
    h.offers = []; h.go("offers"); shot("none")
    h.join(8); h.clock = .8; shot("salary")
    h.stopped = 3; h.sign(); h.clock = 3; shot("joined")
    run.won = False; run.course = 5; shot("burnout", "report")

# 가장 붐비는 상황에서 한 프레임에 걸리는 시간
random.seed(1)
run = g.battle = game.Battle(g.audio, 2)
run.time, run.course, run.hp = 119, 7, 10 ** 9
run.weapons = {game.COMBO + k: 5 for k in (0, 1, 3, 4)}  # 만년필과 가장 무거운 조합 무기 셋
for _ in range(game.MAX_ENEMIES):
    run.add_enemy(random.choice(("book", "clock", "ghost")), 6)
cost = []
for _ in range(600):
    run.time = 119
    run.picks.clear()
    while len(run.enemies) < game.MAX_ENEMIES:
        run.add_enemy("book", 6)
    t = time.perf_counter()
    run.update(1 / 60, (1, 0), *run.auto_aim(), False)
    run.draw(g.screen)
    run.draw_hud(g.screen, True)
    cost.append((time.perf_counter() - t) * 1000)
cost.sort()
print(f"적 {game.MAX_ENEMIES}마리: 평균 {st.mean(cost):.1f}ms, 느린 1% {cost[-6]:.1f}ms (60fps 한도 16.7ms)")

runs = int(sys.argv[1]) if len(sys.argv) > 1 else 20
for bot in sys.argv[3:] or ("idle", "new", "good"):
    for mode, row in enumerate(game.MODES):
        done = []
        for seed in range(runs):
            random.seed(seed * 10 + mode)
            done.append(play(mode, bot))
        boss = [r for r in done if r.course == 8]
        line = f"{bot:5}{row[0]}  졸업 {sum(r.won for r in done)}/{runs}  보스 도달 {len(boss)}  생존 {st.mean(r.time for r in done):.0f}초  레벨 {st.mean(r.level for r in done):.0f}  빌런 처치 {sum(r.villain_down for r in done)}"
        if boss:
            odds = []
            for r in boss:
                g.battle = r
                odds.append(job_odds(r))
            line += f" | 학점 {st.mean(r.gpa for r in boss):.2f} 자격증 {st.mean(sum(map(r.licensed, range(5))) for r in boss):.1f} 취업 {st.mean(o[0] for o in odds):.0%} 대기업 최고 {st.mean(o[1] for o in odds):.0%} 보스전 {st.mean(r.time - 120 * r.pace for r in boss):.0f}초"
        print(line, flush=True)
