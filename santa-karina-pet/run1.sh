# 1. 시스템 기본 도구 설치 (ffmpeg는 yt-dlp 영상 병합용, unzip은 zip 해제용, uv는 Python 패키지 관리용)
sudo apt update && sudo apt install -y ffmpeg git unzip
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. 압축 해제 및 디렉토리 이동
unzip santa-karina-pet.zip
cd santa-karina-pet

# 3. Python 의존성 설치 (uv 사용)
uv sync --group spark

# 4. 영상 다운로드 (누적됨, 여러 번 실행 가능)
chmod +x 1-download-videos.sh 2-extract-cutouts.sh
./1-download-videos.sh "https://www.youtube.com/watch?v=여기에_영상_ID_입력" -o videos

# 5. 누끼 추출 (누적됨)
./2-extract-cutouts.sh -i videos -o frames_rgba
