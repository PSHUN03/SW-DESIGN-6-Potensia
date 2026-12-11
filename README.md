# 취업 서바이벌 · POTENSIA

> 4년을 버티고, 졸업논문을 넘어, 첫 출근까지

과제와 시험에 쫓기는 대학 4년을 한 판의 서바이벌 게임으로 버텨 보는 Python(pygame) 게임입니다.
2026학년도 2학기 소프트웨어디자인 06분반 **2조 POTENSIA**의 기말 프로젝트입니다.

## 바로 플레이

**웹에서 플레이: https://sw-design-6-potensia.vercel.app**

- 설치 없이 브라우저에서 바로 실행됩니다. 처음 불러올 때 10~20초쯤 걸립니다.
- 휴대폰: 화면을 누른 채 끌면 그 방향으로 걷고, 조준과 발사는 자동입니다. 가로 화면을 권장합니다.
- 웹 버전은 PC 버전보다 느릴 수 있고, 기록은 브라우저를 닫으면 사라집니다.

## PC에서 실행

```bash
python potensia.py
```

`potensia.py` 한 파일에 그림과 글꼴이 모두 들어 있습니다. pygame이 없으면 처음 켤 때 설치할지 묻습니다(인터넷 필요).

## 조작

| 키 | 동작 |
|---|---|
| WASD / 방향키 | 이동 |
| 마우스 | 조준과 발사 |
| R | 장전 |
| F | 자동 조준 |
| L | 자동 레벨업 |
| P / ESC | 정지 |
| M | 소리 끄기·켜기 |
| F11 | 전체 화면 |

## 게임 흐름

1. 난이도 고르기: 새내기(2분) · 재학생(2분) · 취준생(6분)
2. 캠퍼스에서 몰려오는 과제를 버티며, 과목마다 정해진 건물 앞에 3초 머물러 출석
3. 레벨업 카드로 무기 10종을 키우고 조합 무기 5종 만들기, 중간·기말 보스와 졸업논문 보스 넘기
4. 성적표 → 회사 지원 → 서류 발표 → 면접 → 연봉 협상 → 입사

## 폴더 구조

| 경로 | 내용 |
|---|---|
| `potensia.py` | 실행 파일 한 개 (src와 그림·글꼴을 합친 것) |
| `src/` | 나눠서 작성한 원본 코드와 그림 (`campus.py`에서 시작) |
| `src/game_art/` | 게임 그림과 글꼴 |
| `web/main.py` | 브라우저용 시작 파일 (pygbag) |
| `public/` | Vercel이 올리는 웹 빌드 결과 |
| `tools/build_single.py` | `src` → `potensia.py` 합치기 |
| `tools/build_web.py` | `potensia.py` → `public/` 웹 빌드 |
| `tools/test_bot.py` | 화면 없이 자동 플레이로 난이도 측정 |

| `src/` 파일 | 역할 |
|---|---|
| `data.py` | 과목, 무기·조합, 회사, 면접 질문, 업적, 난이도 숫자 |
| `campusmap.py` | 건물과 소품의 자리 |
| `battle.py` | 이동, 사격, 적의 행동, 학점, 출석, 전투 화면 |
| `hiring.py` | 합격 확률, 서류, 면접, 입사 화면 |
| `sound.py` | 계산만으로 만든 효과음과 배경 음악 |
| `ui.py`, `assets.py` | 색, 글자, 그림 불러오기 |
| `campus.py` | 화면 전환, 입력, 기록 파일, 설정·업적 화면 |

## 다시 빌드하기

```bash
pip install pygame-ce fonttools pygbag pillow
python tools/build_single.py   # src → potensia.py
python tools/build_web.py      # potensia.py → public/ (웹)
```

## 사용한 것

- Python, [pygame-ce](https://pyga.me), 웹 실행은 [pygbag](https://github.com/pygame-web/pygbag)
- 글꼴: [갈무리(Galmuri)](https://github.com/quiple/galmuri), SIL Open Font License 1.1 (`src/game_art/FONT-LICENSE.txt`)
- 로고·마스코트·캐릭터 그림: AI 이미지 생성 도구로 후보를 만든 뒤 팀이 골라 다듬음
- 효과음·음악: 외부 파일 없이 코드로 합성
