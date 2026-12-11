"""src의 여러 파일과 그림·글꼴을 제출용 .py 하나로 합친다."""
import base64, io, re, textwrap
from pathlib import Path
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "src", ROOT / "potensia.py"
MODULES = ("data", "ui", "sound", "campusmap", "battle", "hiring", "campus")  # 아래쪽 파일이 위쪽 파일을 사용한다
LOCAL = {p.stem for p in SRC.glob("*.py")}

text = {m: (SRC / f"{m}.py").read_text(encoding="utf-8") for m in MODULES}
chars = {ord(c) for t in text.values() for c in t} | set(range(0x20, 0x7F))

def data(path):
    if path.suffix != ".ttf":
        return path.read_bytes()
    font = TTFont(path)
    s = Subsetter(Options(layout_features=[], hinting=False))
    s.populate(unicodes=chars)
    s.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()

imports, bodies, seen = [], [], {}
for m in MODULES:
    lines = []
    for line in text[m].split("\n"):
        hit = re.match(r"(?:from|import) (\w+)", line)
        if hit:
            if hit[1] not in LOCAL and line not in imports:
                imports.append(line)
            continue
        top = re.match(r"(?:def|class) (\w+)|([A-Z_][\w, ]*?) ?=", line)
        if top:
            for n in re.findall(r"\w+", top[1] or top[2]):
                if n in seen and seen[n] != m:
                    raise SystemExit(f"이름 충돌: {n} ({seen[n]}, {m})")
                seen[n] = m
        lines.append(line)
    bodies.append(f"# {'=' * 20} {m} {'=' * 20}\n" + "\n".join(lines).strip("\n"))
# 채점 PC에 pygame이 없으면 묻고 설치한 뒤 이어서 연다 (py 파일 하나만으로 실행되게). 내용은 pygame_guard.py
GUARD = (Path(__file__).parent / "pygame_guard.py").read_text(encoding="utf-8").strip()
imports = [GUARD if line == "import pygame as pg" else line for line in imports]
main = 'if __name__ == "__main__":\n    Game().run()'
assert bodies[-1].endswith(main)
bodies[-1] = bodies[-1][: -len(main)].rstrip()

art = "".join(f'    "{p.name}": """\n' + "\n".join(textwrap.wrap(base64.b64encode(data(p)).decode(), 120)) + '""",\n'
              for p in sorted((SRC / "game_art").iterdir()) if p.suffix in (".png", ".ttf"))
OUT.write_text('''"""취업 서바이벌 | 2조 Potensia
실행: 이 파일 하나만 있으면 됩니다. pygame이 없으면 처음 켤 때 설치할지 묻습니다 (인터넷 필요).
맨 아래 ART는 그림과 글꼴을 글자로 바꿔 넣은 데이터입니다.
"""
import base64
import io
''' + "\n".join(imports) + '''


def asset(name):
    """파일 안에 내장한 그림·글꼴을 꺼낸다."""
    return io.BytesIO(base64.b64decode(ART[name]))


''' + "\n\n\n".join(bodies) + "\n\n\nART = {\n" + art + "}\n\n" + main + "\n", encoding="utf-8", newline="\n")
print(OUT.name, OUT.stat().st_size // 1024, "KB")
