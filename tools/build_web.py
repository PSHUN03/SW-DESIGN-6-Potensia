"""브라우저용 빌드: potensia.py를 web/에 넣고 pygbag로 묶은 뒤, Vercel이 그대로 올리는 public/에 복사한다.
준비: pip install pygbag   실행: python tools/build_web.py"""
import os, shutil, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WEB, PUBLIC = ROOT / "web", ROOT / "public"

shutil.copyfile(ROOT / "potensia.py", WEB / "potensia.py")
env = dict(os.environ, PYTHONUTF8="1")
subprocess.run([sys.executable, "-m", "pygbag", "--build", "--title", "취업 서바이벌 | Potensia", "--ume_block", "0", str(WEB)],
               check=True, env=env)
PUBLIC.mkdir(exist_ok=True)
for old in PUBLIC.iterdir():  # 폴더는 두고 안의 파일만 바꾼다 (미리보기 서버가 폴더를 잡고 있어도 되게)
    shutil.rmtree(old) if old.is_dir() else old.unlink()
shutil.copytree(WEB / "build" / "web", PUBLIC, dirs_exist_ok=True)

# 화면 맞춤: pygbag 기본 크기 계산은 창 비율에 따라 화면이 잘리거나 작아져서, 캔버스 배치를 페이지가 직접 맡는다.
# - 어떤 창에서도 16:9 그대로, 잘리지 않게 가운데에 최대한 크게 (남는 곳은 검은 띠)
# - 겹쳐 있던 viewport 설정 두 줄을 하나로 (휴대폰에서 페이지 폭이 잘못 잡히던 원인)
# - 휴대폰을 세로로 들면 가로로 돌려 달라는 안내
FIT = """
    <style>
        html, body { margin: 0 !important; width: 100%; height: 100%; overflow: hidden !important; background: #0b1220 !important; }
        canvas#canvas {
            position: fixed !important; inset: 0 !important; margin: auto !important;
            width: min(100vw, calc(100vh * 16 / 9)) !important;
            height: min(100vh, calc(100vw * 9 / 16)) !important;
            width: min(100vw, calc(100dvh * 16 / 9)) !important;
            height: min(100dvh, calc(100vw * 9 / 16)) !important;
            image-rendering: pixelated;
        }
        #rotate { display: none; }
        @media (orientation: portrait) and (max-width: 820px) {
            #rotate { display: block; position: fixed; left: 0; right: 0; top: 8%; z-index: 10;
                      color: #62e0b4; font: 600 16px sans-serif; text-align: center; }
        }
    </style>
"""
page = (PUBLIC / "index.html").read_text(encoding="utf-8")
page = page.replace('    <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
                    '    <meta name="viewport" content="height=device-height, initial-scale=1.0">',
                    '    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">')
page = page.replace("user_canvas_managed : 0,", "user_canvas_managed : 1,")
page = page.replace("</head>", FIT + "</head>", 1)
page = page.replace('<div id="infobox">', '<div id="rotate">휴대폰을 가로로 돌리면 더 크게 보여요 ↻</div>\n    <div id="infobox">', 1)
for must in ("viewport-fit=cover", "user_canvas_managed : 1,", "canvas#canvas", 'id="rotate"'):
    assert must in page, must  # pygbag 판이 바뀌어 고칠 자리가 없어지면 바로 알 수 있게
(PUBLIC / "index.html").write_text(page, encoding="utf-8")

icon = Image.open(ROOT / "src" / "game_art" / "mascot.png").convert("RGBA")
icon.thumbnail((256, 256))
icon.save(PUBLIC / "favicon.png")
print("public/ 준비 완료:", ", ".join(sorted(p.name for p in PUBLIC.iterdir())))
