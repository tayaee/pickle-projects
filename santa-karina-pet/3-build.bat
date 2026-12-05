@echo off
uv sync --group win
uv run --group win pyinstaller --onefile --noconsole --add-data "frames_rgba;frames_rgba" --name "SantaKarinaPet" santa_karina_pet.py
echo 빌드 완료! dist\SantaKarinaPet.exe 파일을 실행하세요.
pause
