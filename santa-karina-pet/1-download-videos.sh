#!/usr/bin/env bash
# 1-download-videos.sh — download YouTube video(s) into a directory.
# Accumulates: repeated runs add new videos without deleting existing ones.
# Usage:
#   ./1-download-videos.sh <URL> [<URL>...] [-o|--output DIR]
# Examples:
#   ./1-download-videos.sh "https://www.youtube.com/watch?v=XXXX"
#   ./1-download-videos.sh URL1 URL2 -o videos
#   ./1-download-videos.sh --output my_videos URL1
set -euo pipefail

OUTPUT="videos"

usage() {
    cat <<USAGE
Usage: ./1-download-videos.sh <URL> [<URL>...] [-o|--output DIR]

  <URL>...            One or more YouTube URLs (required).
  -o, --output DIR    Output directory (default: videos).
  -h, --help          Show this help.

Repeated runs accumulate: existing files are never deleted or overwritten.
USAGE
}

URLS=()
while [ $# -gt 0 ]; do
    case "$1" in
        -o|--output)
            [ $# -ge 2 ] || { echo "[download] --output needs a value" >&2; exit 1; }
            OUTPUT="$2"; shift 2;;
        -h|--help)
            usage; exit 0;;
        --)
            shift; while [ $# -gt 0 ]; do URLS+=("$1"); shift; done; break;;
        -*)
            echo "[download] unknown option: $1" >&2; usage >&2; exit 1;;
        *)
            URLS+=("$1"); shift;;
    esac
done

[ ${#URLS[@]} -gt 0 ] || { echo "[download] no URL given" >&2; usage >&2; exit 1; }

mkdir -p "$OUTPUT"
ARCHIVE="$OUTPUT/.downloaded.txt"
touch "$ARCHIVE"

if command -v uv >/dev/null 2>&1; then
    uv sync --group spark >/dev/null
    YTDLP="uv run --group spark yt-dlp"
else
    command -v yt-dlp >/dev/null 2>&1 || { echo "[download] yt-dlp not found (install uv first)" >&2; exit 1; }
    YTDLP="yt-dlp"
fi

for URL in "${URLS[@]}"; do
    echo "[download] -> $URL"
    # --no-overwrites + --download-archive keep repeated runs accumulative.
    # shellcheck disable=SC2086
    $YTDLP \
        -f "bestvideo[height<=1080][ext=mp4]/best[ext=mp4]/best" \
        --no-overwrites \
        --download-archive "$ARCHIVE" \
        -o "$OUTPUT/%(title)s [%(id)s].%(ext)s" \
        "$URL"
done

echo "[download] done. Contents of '$OUTPUT':"
ls -lh "$OUTPUT"
