#!/usr/bin/env bash
# Single-command end-to-end rebuild script for ShikayatSetu Demo Video
# Usage: bash video/build.sh [--voice auto|human|tts]

set -euo pipefail

VOICE_MODE="auto"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --voice)
      VOICE_MODE="$2"
      shift 2
      ;;
    --voice=*)
      VOICE_MODE="${1#*=}"
      shift 1
      ;;
    *)
      shift 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$ROOT_DIR"

echo "=== [1/5] Installing Node dependencies (fonts, playwright-core, static ffmpeg/ffprobe) ==="
npm install --prefix video --no-audit --no-fund

echo "=== [2/5] Running Pass 1 dry-run & synthesizing voice clips (--voice $VOICE_MODE) + Vocal DSP + Foley ==="
python video/pass1_and_tts.py --voice "$VOICE_MODE"

echo "=== [3/5] Building 9-beat master timeline, two-pass -16 LUFS audio mix, QR code & SRT captions ==="
python video/timeline_and_audio.py

echo "=== [4/5] Running Pass 2 4K-to-1080p Lanczos Playwright capture & encoding H.264 MP4 ==="
node video/pass2_render.js

echo "=== [5/5] Running automated ffprobe/WPM/loudness quality gate & 1s contact-sheet extraction ==="
python video/quality_gate.py

echo "=== DONE: video/out/shikayatsetu_demo.mp4, shikayatsetu_demo.srt, thumbnail.png, youtube.txt ==="
