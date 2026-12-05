# Santa Karina Desktop Pet

Windows 활성 창 옆에 붙어 고개를 내밀어 들여다보는 투명 데스크탑 펫 프로그램입니다.

이 프로젝트는 [uv](https://docs.astral.sh/uv/)로 Python 버전을 고정하고 의존성을 관리합니다.
`pyproject.toml` + `uv.lock` + `.python-version`을 사용하며, `requirements-*.txt`는 사용하지 않습니다.

## Pipeline

```bash
# 1. 영상 다운로드 (누적됨 — 여러 번 실행 가능)
./1-download-videos.sh "<YOUTUBE_URL>" [-o videos]

# 2. 누끼 추출 (누적됨 — videos/ -> frames_rgba/)
./2-extract-cutouts.sh [-i videos] [-o frames_rgba]
```

## Setup

```bash
# uv 설치 (미설치 시)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 의존성 동기화 (Linux, 에셋 추출용)
uv sync --group spark

# 의존성 동기화 (Windows, 빌드/실행용)
uv sync --group win
```

## Build & Run

### 1. Asset Extraction (`spark2`)
```bash
./1-download-videos.sh "https://www.youtube.com/watch?v=XXXX" -o videos
./2-extract-cutouts.sh -i videos -o frames_rgba
```

### 2. Windows Build (Windows 10)

```
git pull
uv sync --group win
uv run --group win pyinstaller --onefile --noconsole --add-data "frames_rgba;frames_rgba" --name "SantaKarinaPet" santa_karina_pet.py
.\dist\SantaKarinaPet.exe
```

또는 `3-build.bat`를 실행하세요 (내부적으로 위 `uv` 명령을 수행합니다).

## Release (rea-movie 방식, 번호 연속)

```bash
./4-add.sh
./5-commit.sh "<message>"
./6-bump-version.sh --patch   # --major | --minor | --patch | x.y.z
./7-tag.sh
./8-push.sh
# 또는 한 번에: ./release-patch.sh "<message>"
```
