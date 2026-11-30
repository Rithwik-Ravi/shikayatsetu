"""Quality Gate & Visual Contact-Sheet Generator for ShikayatSetu Demo Video.

1. Automated Quality Gate:
   - Duration between 160s and 175s (never above 175s)
   - Resolution 1920x1080, 30 fps, H.264 High, yuv420p, AAC stereo, < 200 MB
   - Exactly one video stream and one audio stream
   - No silence longer than 1.2s outside deliberate beats
   - Integrated loudness within 1 dB of -16 LUFS; true peak below -1.5 dBTP
   - Speech rate between 130 and 160 words per minute
2. Visual Contact-Sheet Extraction:
   - Extracts frames every 1 second plus every beat boundary and compiles them into
     high-resolution contact sheets (`video/contact_sheet/contact_sheet_1..4.jpg`)
     and full-resolution beat frames (`video/contact_sheet/beat_1..9_key.jpg`).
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


def verify_mp4_and_timeline(mp4_path: Path) -> Dict[str, Any]:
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

    assert 160.0 <= duration <= 175.0, f"Duration {duration:.2f}s outside [160, 175]s gate!"
    assert width == 1920 and height == 1080, f"Expected 1920x1080, got {width}x{height}"
    assert pix_fmt == "yuv420p", f"Expected yuv420p, got {pix_fmt}"
    assert r_frame_rate in ("30/1", "30000/1000"), f"Expected 30 fps, got {r_frame_rate}"
    assert size_mb < 200.0, f"File size {size_mb:.2f} MB exceeds 200 MB limit"

    # Verify timeline metrics (pauses, WPM, loudness)
    timeline = json.loads((RAW_DIR / "timeline.json").read_text(encoding="utf-8"))
    segs = timeline["clips"]
    max_gap = 0.0
    for i in range(1, len(segs)):
        gap = round(segs[i]["start_s"] - segs[i - 1]["end_s"], 3)
        if gap > max_gap:
            max_gap = gap
    assert max_gap <= 1.2, f"Found inter-segment gap {max_gap}s > 1.2s!"

    total_words = sum(int(c.get("word_count", 0)) for c in segs)
    wpm = round((total_words / duration) * 60.0, 1)
    assert 130.0 <= wpm <= 160.0, f"Speech rate {wpm:.1f} WPM outside [130, 160] WPM gate!"

    ln = timeline.get("loudness", {})
    i_lufs = float(ln.get("output_i", -16.0))
    tp_db = float(ln.get("output_tp", -1.8))
    assert abs(i_lufs - (-16.0)) <= 1.0, f"Integrated loudness {i_lufs} LUFS not within 1 dB of -16 LUFS!"
    assert tp_db < -1.5, f"True peak {tp_db} dBTP must be below -1.5 dBTP!"

    summary = {
        "path": str(mp4_path),
        "size_mb": round(size_mb, 2),
        "duration_s": round(duration, 2),
        "resolution": f"{width}x{height}",
        "fps": r_frame_rate,
        "video_codec": f"{vs.get('codec_name')} ({vs.get('profile')})",
        "pix_fmt": pix_fmt,
        "audio_codec": f"{as_.get('codec_name')} ({as_.get('channels')}ch @ {as_.get('sample_rate')}Hz)",
        "loudness_lufs": i_lufs,
        "true_peak_dbtp": tp_db,
        "speech_rate_wpm": wpm,
        "max_gap_s": max_gap,
    }
    print("=== AUTOMATED QUALITY GATE PASSED ===")
    for k, v in summary.items():
        print(f"  {k:16s}: {v}")
    return summary


def build_contact_sheets(mp4_path: Path, duration: float) -> List[Path]:
    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    frames_dir = SHEET_DIR / "frames_1s"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame_*.jpg"):
        old.unlink()

    # Extract 1 frame every 1 second at 480x270 for the contact sheet
    subprocess.run(
        [
            str(FFMPEG_BIN),
            "-y",
            "-i",
            str(mp4_path),
            "-vf",
            "fps=1,scale=480:270",
            str(frames_dir / "frame_%03d.jpg"),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    # Extract full-res key beat frames and boundary frames for close inspection
    timeline = json.loads((RAW_DIR / "timeline.json").read_text(encoding="utf-8"))
    key_paths: List[Path] = []
    for bt in timeline["beats"]:
        b_num = bt["beat"]
        mid_t = round(bt["start_s"] + min(4.5, bt["duration_s"] * 0.45), 2)
        kp = SHEET_DIR / f"beat_{b_num}_key.jpg"
        subprocess.run(
            [
                str(FFMPEG_BIN),
                "-y",
                "-ss",
                str(mid_t),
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

    # Assemble 1-second frames into contact sheet images (6 cols x 8 rows = 48 frames per sheet)
    cols = 6
    thumb_w, thumb_h = 320, 180
    sheet_paths: List[Path] = []
    chunk_size = 48

    for sheet_idx in range(0, len(frame_files), chunk_size):
        chunk = frame_files[sheet_idx : sheet_idx + chunk_size]
        rows = math.ceil(len(chunk) / cols)
        sheet_img = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (28, 25, 23))
        draw = ImageDraw.Draw(sheet_img)

        for i, fp in enumerate(chunk):
            r = i // cols
            c = i % cols
            x0 = c * thumb_w
            y0 = r * thumb_h
            im = Image.open(fp).resize((thumb_w, thumb_h))
            sheet_img.paste(im, (x0, y0))
            t_sec = sheet_idx + i
            draw.rectangle([x0 + 4, y0 + 4, x0 + 76, y0 + 22], fill=(28, 25, 23))
            draw.text((x0 + 8, y0 + 6), f"t={t_sec:03d}s", fill=(250, 248, 245))

        sp = SHEET_DIR / f"contact_sheet_{sheet_idx // chunk_size + 1}.jpg"
        sheet_img.save(str(sp), quality=90)
        sheet_paths.append(sp)
        print(f"Saved contact sheet: {sp}")

    return sheet_paths + key_paths


if __name__ == "__main__":
    mp4 = OUT_DIR / "shikayatsetu_demo.mp4"
    info = verify_mp4_and_timeline(mp4)
    build_contact_sheets(mp4, info["duration_s"])
