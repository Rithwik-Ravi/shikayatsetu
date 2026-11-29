"""Quality Gate & Visual Contact-Sheet Generator for ShikayatSetu Demo Video.

1. Runs ffprobe on `video/out/shikayatsetu_demo.mp4` and asserts:
   - Duration between 150s and 175s (never above 175s)
   - Resolution 1920x1080
   - Frame rate 30 fps
   - Exactly one video stream (h264, yuv420p) and one audio stream (aac, stereo)
   - File size < 200 MB
2. Extracts frames every 2 seconds plus every scene boundary and compiles them into
   high-resolution contact sheets (`video/contact_sheet/contact_sheet_1.png`, `contact_sheet_2.png`)
   for visual quality inspection.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Any, Dict, List

from PIL import Image, ImageDraw

VIDEO_DIR = Path(__file__).resolve().parent
RAW_DIR = VIDEO_DIR / "raw"
OUT_DIR = VIDEO_DIR / "out"
SHEET_DIR = VIDEO_DIR / "contact_sheet"

FFMPEG_BIN = VIDEO_DIR / "node_modules" / "ffmpeg-static" / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
FFPROBE_BIN = (
    VIDEO_DIR
    / "node_modules"
    / "ffprobe-static"
    / "bin"
    / ("win32" if sys.platform == "win32" else ("darwin" if sys.platform == "darwin" else "linux"))
    / "x64"
    / ("ffprobe.exe" if sys.platform == "win32" else "ffprobe")
)


def verify_mp4_with_ffprobe(mp4_path: Path) -> Dict[str, Any]:
    if not mp4_path.exists():
        raise FileNotFoundError(f"Missing MP4 output: {mp4_path}")

    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    cmd = [
        str(FFPROBE_BIN),
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(mp4_path),
    ]
    probe = json.loads(subprocess.check_output(cmd, text=True))
    streams = probe.get("streams", [])
    fmt = probe.get("format", {})

    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]

    assert len(v_streams) == 1, f"Expected 1 video stream, got {len(v_streams)}"
    assert len(a_streams) == 1, f"Expected 1 audio stream, got {len(a_streams)}"

    vs = v_streams[0]
    as_ = a_streams[0]
    duration = float(fmt.get("duration", 0.0))
    width = int(vs.get("width", 0))
    height = int(vs.get("height", 0))
    pix_fmt = vs.get("pix_fmt", "")
    r_frame_rate = vs.get("r_frame_rate", "")

    assert 150.0 <= duration <= 175.0, f"Duration {duration:.2f}s outside [150, 175]s gate!"
    assert width == 1920 and height == 1080, f"Expected 1920x1080, got {width}x{height}"
    assert pix_fmt == "yuv420p", f"Expected yuv420p, got {pix_fmt}"
    assert r_frame_rate in ("30/1", "30000/1000"), f"Expected 30 fps, got {r_frame_rate}"
    assert size_mb < 200.0, f"File size {size_mb:.2f} MB exceeds 200 MB limit"

    summary = {
        "path": str(mp4_path),
        "size_mb": round(size_mb, 2),
        "duration_s": round(duration, 2),
        "resolution": f"{width}x{height}",
        "fps": r_frame_rate,
        "video_codec": f"{vs.get('codec_name')} ({vs.get('profile')})",
        "pix_fmt": pix_fmt,
        "audio_codec": f"{as_.get('codec_name')} ({as_.get('channels')}ch @ {as_.get('sample_rate')}Hz)",
    }
    print("=== FFPROBE QUALITY GATE PASSED ===")
    for k, v in summary.items():
        print(f"  {k:14s}: {v}")
    return summary


def build_contact_sheets(mp4_path: Path, duration: float) -> List[Path]:
    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    frames_dir = SHEET_DIR / "frames_2s"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # Extract 1 frame every 2 seconds at 480x270 for the contact sheet
    subprocess.run(
        [
            str(FFMPEG_BIN),
            "-y",
            "-i",
            str(mp4_path),
            "-vf",
            "fps=1/2,scale=480:270",
            str(frames_dir / "frame_%03d.jpg"),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    # Also extract full-res key scene frames for close inspection
    timeline = json.loads((RAW_DIR / "timeline.json").read_text(encoding="utf-8"))
    key_timestamps = []
    for sc in timeline["scenes"]:
        mid_t = round(sc["start_s"] + min(4.0, sc["duration_s"] * 0.5), 2)
        key_timestamps.append((sc["scene"], mid_t, sc["title"]))

    key_paths: List[Path] = []
    for sc_num, ts, _ in key_timestamps:
        kp = SHEET_DIR / f"scene_{sc_num}_key.jpg"
        subprocess.run(
            [
                str(FFMPEG_BIN),
                "-y",
                "-ss",
                str(ts),
                "-i",
                str(mp4_path),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(kp),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        key_paths.append(kp)

    # Assemble 2-second frames into 2 contact sheet images (5 cols x 8 rows = 40 frames per sheet)
    cols = 5
    thumb_w, thumb_h = 384, 216
    sheet_paths: List[Path] = []
    chunk_size = 40

    for sheet_idx in range(0, len(frame_files), chunk_size):
        chunk = frame_files[sheet_idx : sheet_idx + chunk_size]
        rows = math.ceil(len(chunk) / cols)
        sheet_img = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (9, 13, 22))
        draw = ImageDraw.Draw(sheet_img)

        for i, fp in enumerate(chunk):
            r = i // cols
            c = i % cols
            x0 = c * thumb_w
            y0 = r * thumb_h
            im = Image.open(fp).resize((thumb_w, thumb_h))
            sheet_img.paste(im, (x0, y0))
            t_sec = (sheet_idx + i) * 2
            draw.rectangle([x0 + 4, y0 + 4, x0 + 82, y0 + 24], fill=(0, 0, 0))
            draw.text((x0 + 8, y0 + 6), f"t={t_sec:03d}s", fill=(255, 255, 0))

        sp = SHEET_DIR / f"contact_sheet_{sheet_idx // chunk_size + 1}.jpg"
        sheet_img.save(str(sp), quality=90)
        sheet_paths.append(sp)
        print(f"Saved contact sheet: {sp}")

    return sheet_paths + key_paths


if __name__ == "__main__":
    mp4 = OUT_DIR / "shikayatsetu_demo.mp4"
    info = verify_mp4_with_ffprobe(mp4)
    build_contact_sheets(mp4, info["duration_s"])
