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
if PUBLIC.exists():
    shutil.rmtree(PUBLIC)
shutil.copytree(WEB / "build" / "web", PUBLIC)
icon = Image.open(ROOT / "src" / "game_art" / "mascot.png").convert("RGBA")
icon.thumbnail((256, 256))
icon.save(PUBLIC / "favicon.png")
print("public/ 준비 완료:", ", ".join(sorted(p.name for p in PUBLIC.iterdir())))
