# 1. Pickle-projects 리포지토리 최신화 (또는 최초 clone)
cd $HOME\Pickle-projects
git pull
cd santa-karina-pet

# 2. Windows 빌드용 Python 패키지 설치 (uv 사용)
uv sync --group win

# 3. 단일 실행 파일(.exe) 빌드 (3-build.bat 실행과 동일)
uv run --group win pyinstaller --onefile --noconsole --add-data "frames_rgba;frames_rgba" --name "SantaKarinaPet" santa_karina_pet.py

# 4. 빌드된 프로그램 실행
.\dist\SantaKarinaPet.exe
