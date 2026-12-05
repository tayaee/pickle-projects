#!/usr/bin/env bash
# 2-extract-cutouts.sh — extract background-removed PNG cutouts from video(s).
# Usage:
#   ./2-extract-cutouts.sh [-i|--input VIDEOS-DIR] [-o|--output CUTOUTS-DIR]
#                          [--start-sec SEC] [--duration-sec SEC]
#                          [--height PX] [--model NAME] [--force]
# Defaults: input=videos, output=frames_rgba, start=15, duration=8,
#           height=360, model=birefnet-general.
# Accumulates: output dir is never cleared; per-video prefix avoids collisions.
#   Re-running skips videos that already have cutouts (unless --force).
set -euo pipefail

INPUT="videos"
OUTPUT="frames_rgba"
START_SEC=15
DURATION_SEC=8
TARGET_HEIGHT=360
MODEL="birefnet-general"
FORCE=0

usage() {
    cat <<USAGE
Usage: ./2-extract-cutouts.sh [options]

  -i, --input DIR       Videos directory (default: videos).
  -o, --output DIR      Cutouts directory (default: frames_rgba).
      --start-sec SEC   Loop start time in seconds (default: 15).
      --duration-sec S  Extraction length in seconds (default: 8).
      --height PX       Character height in px (default: 360).
      --model NAME      rembg model (default: birefnet-general).
      --force           Re-extract even if cutouts already exist.
  -h, --help            Show this help.
USAGE
}

while [ $# -gt 0 ]; do
    case "$1" in
        -i|--input) INPUT="$2"; shift 2;;
        -o|--output) OUTPUT="$2"; shift 2;;
        --start-sec) START_SEC="$2"; shift 2;;
        --duration-sec) DURATION_SEC="$2"; shift 2;;
        --height) TARGET_HEIGHT="$2"; shift 2;;
        --model) MODEL="$2"; shift 2;;
        --force) FORCE=1; shift;;
        -h|--help) usage; exit 0;;
        *) echo "[extract] unknown option: $1" >&2; usage >&2; exit 1;;
    esac
done

[ -d "$INPUT" ] || { echo "[extract] input dir not found: $INPUT (run ./1-download-videos.sh first)" >&2; exit 1; }

command -v uv >/dev/null 2>&1 || { echo "[extract] uv not found — install it first (see README)" >&2; exit 1; }
uv sync --group spark >/dev/null

export CUTOUT_INPUT="$INPUT"
export CUTOUT_OUTPUT="$OUTPUT"
export CUTOUT_START="$START_SEC"
export CUTOUT_DURATION="$DURATION_SEC"
export CUTOUT_HEIGHT="$TARGET_HEIGHT"
export CUTOUT_MODEL="$MODEL"
export CUTOUT_FORCE="$FORCE"

uv run --group spark python3 - <<'PY'
import glob
import os
import re
import sys

import cv2
from PIL import Image
from rembg import new_session, remove

in_dir = os.environ["CUTOUT_INPUT"]
out_dir = os.environ["CUTOUT_OUTPUT"]
start_sec = int(os.environ["CUTOUT_START"])
duration_sec = int(os.environ["CUTOUT_DURATION"])
target_h = int(os.environ["CUTOUT_HEIGHT"])
model = os.environ["CUTOUT_MODEL"]
force = os.environ["CUTOUT_FORCE"] == "1"

os.makedirs(out_dir, exist_ok=True)

patterns = ("*.mp4", "*.webm", "*.mkv", "*.mov", "*.m4v")
videos = []
for p in patterns:
    videos.extend(glob.glob(os.path.join(in_dir, p)))
videos.sort()

if not videos:
    print(f"[extract] no video files in '{in_dir}'", file=sys.stderr)
    sys.exit(1)

print(f"[extract] model({model}) loading...")
# Force CPU provider: boxes without CUDA/cuDNN crash if ORT tries the GPU EP.
session = new_session(model, providers=["CPUExecutionProvider"])

def safe_base(path):
    base = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r"[^A-Za-z0-9._-]+", "_", base)[:80].strip("_") or "video"

total = 0
for video in videos:
    prefix = safe_base(video)
    existing = sorted(glob.glob(os.path.join(out_dir, f"{prefix}_*.png")))
    if existing and not force:
        print(f"[extract] skip '{video}' ({len(existing)} cutouts already exist, use --force to redo)")
        continue

    # Remove stale cutouts for this video when forcing a re-extract.
    for f in existing:
        os.remove(f)

    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        print(f"[extract] cannot open '{video}', skipping", file=sys.stderr)
        continue
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    start_f = int(start_sec * fps)
    end_f = int((start_sec + duration_sec) * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)

    saved = 0
    curr = start_f
    while cap.isOpened() and curr < end_f:
        ret, frame = cap.read()
        if not ret:
            break
        h, w, _ = frame.shape
        target_w = int(w * (target_h / h))
        resized = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        out_img = remove(Image.fromarray(rgb), session=session)
        bbox = out_img.getbbox()
        if bbox:
            out_img = out_img.crop((bbox[0], 0, bbox[2], target_h))
        out_img.save(os.path.join(out_dir, f"{prefix}_{saved:04d}.png"))
        saved += 1
        curr += 1
        if saved % 30 == 0:
            print(f"  -> {prefix}: {saved} frames...")
    cap.release()
    print(f"[extract] '{video}' -> {saved} cutouts")
    total += saved

print(f"[extract] done: {total} new cutouts in '{out_dir}'")
PY

echo "[extract] output '$OUTPUT':"
ls "$OUTPUT" | head -n 20
echo "[extract] total files: $(ls -1 "$OUTPUT" | wc -l)"
