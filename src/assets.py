"""그림·글꼴 파일을 여는 곳. 제출용 .py를 만들 때는 파일 안에 내장한 데이터로 바뀐다."""
import io
from pathlib import Path


def asset(name):
    return io.BytesIO((Path(__file__).parent / "game_art" / name).read_bytes())
