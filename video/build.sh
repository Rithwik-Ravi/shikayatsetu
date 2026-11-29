#!/usr/bin/env bash
# Single-command end-to-end rebuild script for ShikayatSetu Demo Video
# Usage: bash video/build.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$ROOT_DIR"

echo "=== [1/5] Installing Node dependencies (fonts, playwright-core, static ffmpeg/ffprobe) ==="
npm install --prefix video --no-audit --no-fund

echo "=== [2/5] Running Pass 1 dry-run & synthesizing 3-voice edge-tts audio + SFX ==="
python video/pass1_and_tts.py

echo "=== [3/5] Building master timeline, two-pass -16 LUFS audio mix, QR code & SRT captions ==="
python video/timeline_and_audio.py

echo "=== [4/5] Running Pass 2 Playwright 1920x1080 real-app capture & encoding H.264 MP4 ==="
node video/pass2_render.js

echo "=== [5/5] Running ffprobe quality gate & contact-sheet verification ==="
python video/quality_gate.py

echo "=== DONE: video/out/shikayatsetu_demo.mp4, shikayatsetu_demo.srt, thumbnail.png, youtube.txt ==="
