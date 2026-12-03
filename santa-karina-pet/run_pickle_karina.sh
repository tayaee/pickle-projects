#!/usr/bin/env bash
set -e

# ==========================================
# [설정 영역] 원하는 유튜브 URL과 리포 URL 확인
# ==========================================
export YOUTUBE_URL="https://www.youtube.com/watch?v=여기에_영상_ID_입력"
GIT_REMOTE_URL="https://github.com/tayaee/Pickle-projects.git"
REPO_DIR="$HOME/Pickle-projects"
PROJECT_SUBDIR="santa-karina-pet"

export START_SEC=15       # 루프 시작 시간(초)
export DURATION_SEC=8     # 추출 길이(초)
export TARGET_HEIGHT=360  # 캐릭터 세로 크기(px)
export REMBG_MODEL="birefnet-general"
# ==========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[1/4] Pickle-projects 리포지토리 및 패키지 준비..."
if [ ! -d "$REPO_DIR/.git" ]; then
    git clone "$GIT_REMOTE_URL" "$REPO_DIR"
fi

mkdir -p "$REPO_DIR/$PROJECT_SUBDIR"
cp -f "$SCRIPT_DIR/extract_karina.py" "$REPO_DIR/$PROJECT_SUBDIR/"
cp -f "$SCRIPT_DIR/santa_karina_pet.py" "$REPO_DIR/$PROJECT_SUBDIR/"
cp -f "$SCRIPT_DIR/build_win.bat" "$REPO_DIR/$PROJECT_SUBDIR/"
cp -f "$SCRIPT_DIR/README.md" "$REPO_DIR/$PROJECT_SUBDIR/"
cp -f "$SCRIPT_DIR/requirements-spark.txt" "$REPO_DIR/$PROJECT_SUBDIR/"
cp -f "$SCRIPT_DIR/requirements-win.txt" "$REPO_DIR/$PROJECT_SUBDIR/"
cp -f "$SCRIPT_DIR/.gitignore" "$REPO_DIR/$PROJECT_SUBDIR/"

cd "$REPO_DIR/$PROJECT_SUBDIR"
pip install -q -r requirements-spark.txt

echo "[2/4] 누끼 추출 실행 (BiRefNet)..."
python3 extract_karina.py

echo "[3/4] Pickle-projects 리포지토리 커밋 및 푸시..."
cd "$REPO_DIR"
git add "$PROJECT_SUBDIR/"
git commit -m "Add santa-karina-pet assets and Windows desktop pet source"
git push -u origin HEAD

echo "[4/4] 완료! Pickle-projects/$PROJECT_SUBDIR 경로에 푸시되었습니다."
