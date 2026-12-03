import os
import subprocess
import cv2
from PIL import Image
from rembg import remove, new_session

# ==========================================
# 설정 영역
# ==========================================
YOUTUBE_URL = os.environ.get("YOUTUBE_URL", "https://www.youtube.com/watch?v=여기에_영상_ID_입력")
RAW_VIDEO = "karina_raw.mp4"
OUT_DIR = "frames_rgba"
START_SEC = int(os.environ.get("START_SEC", 15))
DURATION_SEC = int(os.environ.get("DURATION_SEC", 8))
TARGET_HEIGHT = int(os.environ.get("TARGET_HEIGHT", 360))
MODEL_NAME = os.environ.get("REMBG_MODEL", "birefnet-general")
# ==========================================


def main():
    if not os.path.exists(RAW_VIDEO):
        print("[1/3] 유튜브 영상 다운로드 중...")
        subprocess.run([
            "yt-dlp",
            "-f", "bestvideo[height<=1080][ext=mp4]/best[ext=mp4]",
            "-o", RAW_VIDEO,
            YOUTUBE_URL
        ], check=True)

    print(f"[2/3] 배경제거 모델({MODEL_NAME}) 초기화 중...")
    session = new_session(MODEL_NAME)
    os.makedirs(OUT_DIR, exist_ok=True)

    cap = cv2.VideoCapture(RAW_VIDEO)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    start_f = int(START_SEC * fps)
    end_f = int((START_SEC + DURATION_SEC) * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)

    print(f"[3/3] 총 {max(0, end_f - start_f)} 프레임 누끼 추출 시작...")
    saved = 0
    curr = start_f
    while cap.isOpened() and curr < end_f:
        ret, frame = cap.read()
        if not ret:
            break
        h, w, _ = frame.shape
        target_w = int(w * (TARGET_HEIGHT / h))
        resized = cv2.resize(frame, (target_w, TARGET_HEIGHT), interpolation=cv2.INTER_AREA)

        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        out_img = remove(Image.fromarray(rgb), session=session)

        # 좌우 투명 여백 타이트하게 크롭 (활성 창 테두리에 바짝 붙도록 처리)
        bbox = out_img.getbbox()
        if bbox:
            out_img = out_img.crop((bbox[0], 0, bbox[2], TARGET_HEIGHT))

        out_img.save(f"{OUT_DIR}/frame_{saved:04d}.png")
        saved += 1
        curr += 1
        if saved % 30 == 0:
            print(f"  -> {saved} 프레임 추출 완료...")

    cap.release()
    print(f"누끼 추출 완료: '{OUT_DIR}' 폴더에 총 {saved} 프레임 저장됨.")


if __name__ == "__main__":
    main()
