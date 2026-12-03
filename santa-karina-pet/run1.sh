# 1. 시스템 기본 도구 설치 (ffmpeg는 yt-dlp 영상 병합용, unzip은 zip 해제용)
sudo apt update && sudo apt install -y ffmpeg git unzip python3-pip

# 2. 압축 해제 및 디렉토리 이동
unzip santa-karina-pet.zip
cd santa-karina-pet

# 3. Python 의존성 설치 (또는 uv 사용 시: uv pip install -r requirements-spark.txt)
pip install -r requirements-spark.txt

# 4. run_pickle_karina.sh 상단의 YOUTUBE_URL을 실제 직캠 주소로 수정
nano run_pickle_karina.sh

# 5. 실행 권한 부여 및 에셋 추출 + Pickle-projects 리포 푸시 실행
chmod +x run_pickle_karina.sh
./run_pickle_karina.sh
