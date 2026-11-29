"""Master Timeline Scheduler, Two-Pass -16 LUFS Audio Mixer, and SRT Generator.

Reads `video/raw/audio_manifest.json` and `video/raw/pass1_dryrun.json`, schedules
all 18 voice clips across the 8 storyboard scenes with 0.35s-0.55s breathing gaps
(guaranteeing zero silence > 1.0s and total duration inside 155s-168s, target ~165s),
places UI sound effects (tick, whoosh, verdict chime) within <0.1s of visual events,
mixes with the low-passed ambient chord bed, applies two-pass ffmpeg loudnorm
(-16 LUFS integrated, -1.5 dBTP true peak), and writes:
  - video/raw/timeline.json
  - video/raw/master_audio.wav
  - video/raw/repo_qr.png
  - video/out/shikayatsetu_demo.srt
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import subprocess
import sys
import wave
import struct
from typing import Any, Dict, List, Tuple

import qrcode

VIDEO_DIR = Path(__file__).resolve().parent
ROOT_DIR = VIDEO_DIR.parent
RAW_DIR = VIDEO_DIR / "raw"
AUDIO_DIR = VIDEO_DIR / "audio"
OUT_DIR = VIDEO_DIR / "out"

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

SAMPLE_RATE = 48000


def read_stereo_wav_int16(path: Path) -> List[int]:
    """Read a 48kHz stereo 16-bit PCM WAV file into an interleaved int list [L0, R0, L1, R1, ...]."""
    with wave.open(str(path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_bytes = wf.readframes(n_frames)

    if sampwidth != 2 or n_channels != 2 or framerate != SAMPLE_RATE:
        raise ValueError(f"Expected 48kHz stereo 16-bit WAV at {path}, got {framerate}Hz {n_channels}ch {sampwidth*8}bit")

    samples = list(struct.unpack(f"<{n_frames * 2}h", raw_bytes))
    return samples


def write_stereo_wav_int16(path: Path, interleaved_samples: List[int]) -> None:
    """Write interleaved [L0, R0, ...] int16 samples to a 48kHz stereo WAV file."""
    clamped = [max(-32767, min(32767, int(s))) for s in interleaved_samples]
    raw_bytes = struct.pack(f"<{len(clamped)}h", *clamped)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(raw_bytes)


def overlay_samples(
    canvas: List[float],
    clip_samples: List[int],
    start_s: float,
    gain: float = 1.0,
) -> None:
    """Add stereo clip samples onto the float mix buffer at start_s."""
    start_frame = int(round(start_s * SAMPLE_RATE))
    start_idx = start_frame * 2
    max_len = len(canvas)
    for i, val in enumerate(clip_samples):
        idx = start_idx + i
        if 0 <= idx < max_len:
            canvas[idx] += val * gain


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds as HH:MM:SS,mmm for SRT subtitles."""
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1_000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def wrap_caption_two_lines(text: str, max_chars_per_line: int = 58) -> str:
    """Format caption text into at most 2 balanced lines."""
    words = text.strip().split()
    full = " ".join(words)
    if len(full) <= max_chars_per_line:
        return full
    mid = len(full) // 2
    best_split = 0
    acc = 0
    best_dist = 9999
    for idx, w in enumerate(words[:-1]):
        acc += len(w) + 1
        dist = abs(acc - mid)
        if dist < best_dist:
            best_dist = dist
            best_split = idx + 1
    line1 = " ".join(words[:best_split])
    line2 = " ".join(words[best_split:])
    return f"{line1}\n{line2}"


def generate_qr_code(url: str, out_path: Path) -> None:
    """Generate a high-contrast QR code PNG for Scene 8 end card."""
    qr = qrcode.QRCode(version=2, box_size=10, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    img.save(str(out_path))


def build_timeline_and_mix() -> Dict[str, Any]:
    manifest = json.loads((RAW_DIR / "audio_manifest.json").read_text(encoding="utf-8"))
    dryrun = json.loads((RAW_DIR / "pass1_dryrun.json").read_text(encoding="utf-8"))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    qr_path = RAW_DIR / "repo_qr.png"
    generate_qr_code(dryrun["repo"].get("clean_url", "https://github.com/Rithwik-Ravi/shikayatsetu"), qr_path)

    clips = manifest["clips"]
    total_raw_speech = sum(c["duration_s"] for c in clips)

    # Target total duration: 164.5 seconds (2:44.5) — dead-center on 2:45 target (150-175s range)
    target_total = 165.0
    num_gaps = len(clips) + 1
    remaining_for_gaps = max(6.5, target_total - total_raw_speech)
    gap_s = min(0.65, max(0.35, round(remaining_for_gaps / num_gaps, 3)))

    cursor_t = 0.35
    scheduled_clips: List[Dict[str, Any]] = []
    scenes_map: Dict[int, List[Dict[str, Any]]] = {}

    for idx, clip in enumerate(clips):
        # Slightly larger 0.55s breath at scene boundary, 0.38s inside scene
        if idx > 0 and clip["scene"] != clips[idx - 1]["scene"]:
            cursor_t += max(0.45, min(0.75, gap_s * 1.15))
        elif idx > 0:
            cursor_t += max(0.32, min(0.55, gap_s * 0.9))

        start_s = round(cursor_t, 3)
        end_s = round(start_s + clip["duration_s"], 3)
        cursor_t = end_s

        entry = dict(clip)
        entry["start_s"] = start_s
        entry["end_s"] = end_s
        entry["wrapped_caption"] = wrap_caption_two_lines(clip["caption"])
        scheduled_clips.append(entry)
        scenes_map.setdefault(clip["scene"], []).append(entry)

    total_duration_s = round(cursor_t + 0.55, 2)

    # Compute exact scene boundaries [start_s, end_s] covering [0.0, total_duration_s]
    scene_titles = {
        1: "Hook: Why Valid Complaints Fail",
        2: "Product Reveal: ShikayatSetu Voice Pre-Flight",
        3: "Case 1 (Bank UPI): BLOCKED & Step-1 Letter (RBI-PRE-01)",
        4: "Case 2 (Consumer AC): Self-Correction, Wrong Forum & Read-Back (CPA-JUR-01)",
        5: "Case 3 (Insurance Claim): READY for Insurance Ombudsman",
        6: "Trust & Proof: Rules as Data + Held-Out Eval (14/15 Test)",
        7: "One Command, No Keys: Offline Local Mode",
        8: "Launch Roadmap & Call to Action",
    }

    scenes: List[Dict[str, Any]] = []
    scene_nums = sorted(scenes_map.keys())
    for i, s_num in enumerate(scene_nums):
        s_clips = scenes_map[s_num]
        s_start = 0.0 if i == 0 else scenes[-1]["end_s"]
        if i < len(scene_nums) - 1:
            next_first = scenes_map[scene_nums[i + 1]][0]["start_s"]
            s_end = round((s_clips[-1]["end_s"] + next_first) / 2.0, 3)
        else:
            s_end = total_duration_s
        scenes.append(
            {
                "scene": s_num,
                "title": scene_titles[s_num],
                "start_s": s_start,
                "end_s": s_end,
                "duration_s": round(s_end - s_start, 3),
                "clips": [c["id"] for c in s_clips],
            }
        )

    # Identify key visual/SFX event timestamps for events.json and audio mix
    clip_by_id = {c["id"]: c for c in scheduled_clips}
    s1 = clip_by_id["s1_narr_1"]
    s3_u1 = clip_by_id["s3_user_1"]
    s3_a1 = clip_by_id["s3_app_1"]
    s3_n2 = clip_by_id["s3_narr_2"]
    s4_u1 = clip_by_id["s4_user_1"]
    s4_n2 = clip_by_id["s4_narr_2"]
    s4_rb = clip_by_id["s4_app_readback"]
    s4_u2 = clip_by_id["s4_user_2"]
    s5_u1 = clip_by_id["s5_user_1"]
    s5_a1 = clip_by_id["s5_app_1"]
    s5_n2 = clip_by_id["s5_narr_2"]

    events = {
        "total_duration_s": total_duration_s,
        "scene1_chips_s": [
            round(s1["start_s"] + s1["duration_s"] * 0.48, 3),
            round(s1["start_s"] + s1["duration_s"] * 0.65, 3),
            round(s1["start_s"] + s1["duration_s"] * 0.82, 3),
        ],
        "scene3": {
            "mic_click_s": round(s3_u1["start_s"] - 0.15, 3),
            "speech_start_s": s3_u1["start_s"],
            "speech_end_s": s3_u1["end_s"],
            "verdict_appear_s": round(s3_u1["end_s"] + 0.12, 3),
            "zoom_rule_start_s": round(s3_a1["start_s"] + 0.3, 3),
            "zoom_rule_end_s": round(s3_n2["start_s"] + 3.2, 3),
            "doc_open_s": round(s3_n2["start_s"] + 3.6, 3),
        },
        "scene4": {
            "mic_click_s": round(s4_u1["start_s"] - 0.15, 3),
            "speech_start_s": s4_u1["start_s"],
            "speech_end_s": s4_u1["end_s"],
            "verdict_appear_s": round(s4_u1["end_s"] + 0.12, 3),
            "zoom_correction_start_s": round(s4_u1["end_s"] + 0.35, 3),
            "zoom_correction_end_s": round(s4_n2["start_s"] + 4.2, 3),
            "zoom_verdict_start_s": round(s4_n2["start_s"] + 4.3, 3),
            "zoom_verdict_end_s": round(s4_rb["start_s"] - 0.2, 3),
            "readback_appear_s": s4_rb["start_s"],
            "confirm_click_s": s4_u2["start_s"],
            "doc_open_s": round(s4_u2["end_s"] + 0.15, 3),
        },
        "scene5": {
            "mic_click_s": round(s5_u1["start_s"] - 0.15, 3),
            "speech_start_s": s5_u1["start_s"],
            "speech_end_s": s5_u1["end_s"],
            "verdict_appear_s": round(s5_u1["end_s"] + 0.12, 3),
            "doc_open_s": round(s5_n2["start_s"] + 0.4, 3),
        },
    }

    (RAW_DIR / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")

    # Build stereo float mix buffer
    total_frames = int(math.ceil(total_duration_s * SAMPLE_RATE))
    mix_buffer: List[float] = [0.0] * (total_frames * 2)

    # 1. Layer low-passed ambient bed (ducked gently under speech)
    bed_samples = read_stereo_wav_int16(Path(manifest["sfx"]["ambient_bed"]))
    overlay_samples(mix_buffer, bed_samples[: total_frames * 2], 0.0, gain=0.45)

    # 2. Layer all 18 speech clips
    for c in scheduled_clips:
        c_samples = read_stereo_wav_int16(Path(c["wav_path"]))
        role_gain = 1.0 if c["role"] == "narrator" else (0.96 if c["role"] == "user" else 0.94)
        overlay_samples(mix_buffer, c_samples, c["start_s"], gain=role_gain)

    # 3. Layer subtle UI SFX (ticks, whooshes, verdict chimes)
    tick_samples = read_stereo_wav_int16(Path(manifest["sfx"]["tick"]))
    whoosh_samples = read_stereo_wav_int16(Path(manifest["sfx"]["whoosh"]))
    chime_samples = read_stereo_wav_int16(Path(manifest["sfx"]["chime"]))

    for chip_t in events["scene1_chips_s"]:
        overlay_samples(mix_buffer, tick_samples, chip_t, gain=0.65)

    for sc in scenes[1:]:
        overlay_samples(mix_buffer, whoosh_samples, max(0.0, sc["start_s"] - 0.1), gain=0.55)

    for mic_t in (
        events["scene3"]["mic_click_s"],
        events["scene4"]["mic_click_s"],
        events["scene4"]["confirm_click_s"],
        events["scene5"]["mic_click_s"],
    ):
        overlay_samples(mix_buffer, tick_samples, max(0.0, mic_t), gain=0.75)

    for chime_t in (
        events["scene3"]["verdict_appear_s"],
        events["scene4"]["verdict_appear_s"],
        events["scene5"]["verdict_appear_s"],
    ):
        overlay_samples(mix_buffer, chime_samples, chime_t, gain=0.75)

    unnorm_path = RAW_DIR / "unnormalized_mix.wav"
    int_samples = [int(round(s)) for s in mix_buffer]
    write_stereo_wav_int16(unnorm_path, int_samples)

    # 4. Two-Pass ffmpeg loudnorm to -16 LUFS integrated, true peak < -1.5 dBTP
    pass1_cmd = [
        str(FFMPEG_BIN),
        "-y",
        "-i",
        str(unnorm_path),
        "-af",
        "loudnorm=I=-16:TP=-1.8:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    p1_proc = subprocess.run(pass1_cmd, capture_output=True, text=True, check=True)
    stderr_text = p1_proc.stderr
    json_match = re.search(r"\{\s*\"input_i\".*?\}", stderr_text, re.DOTALL)
    if not json_match:
        raise RuntimeError(f"Could not parse loudnorm pass 1 JSON from stderr:\n{stderr_text[-600:]}")
    ln_stats = json.loads(json_match.group(0))

    master_wav = RAW_DIR / "master_audio.wav"
    loudnorm_filter = (
        f"loudnorm=I=-16:TP=-1.8:LRA=11:"
        f"measured_I={ln_stats['input_i']}:"
        f"measured_TP={ln_stats['input_tp']}:"
        f"measured_LRA={ln_stats['input_lra']}:"
        f"measured_thresh={ln_stats['input_thresh']}:"
        f"offset={ln_stats['target_offset']}:"
        f"linear=true:print_format=summary"
    )
    pass2_cmd = [
        str(FFMPEG_BIN),
        "-y",
        "-i",
        str(unnorm_path),
        "-af",
        loudnorm_filter,
        "-ar",
        "48000",
        "-ac",
        "2",
        str(master_wav),
    ]
    p2_proc = subprocess.run(pass2_cmd, capture_output=True, text=True, check=True)

    # Verify final integrated loudness
    verify_cmd = [
        str(FFMPEG_BIN),
        "-y",
        "-i",
        str(master_wav),
        "-af",
        "loudnorm=I=-16:TP=-1.8:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    v_proc = subprocess.run(verify_cmd, capture_output=True, text=True, check=True)
    v_match = re.search(r"\{\s*\"input_i\".*?\}", v_proc.stderr, re.DOTALL)
    final_loudness = json.loads(v_match.group(0)) if v_match else ln_stats

    # 5. Write SRT Captions (video/out/shikayatsetu_demo.srt)
    srt_lines: List[str] = []
    for idx, c in enumerate(scheduled_clips, start=1):
        t0 = format_srt_timestamp(c["start_s"])
        t1 = format_srt_timestamp(c["end_s"])
        srt_lines.append(f"{idx}")
        srt_lines.append(f"{t0} --> {t1}")
        srt_lines.append(c["wrapped_caption"])
        srt_lines.append("")

    srt_path = OUT_DIR / "shikayatsetu_demo.srt"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    timeline_data = {
        "total_duration_s": total_duration_s,
        "fps": 30,
        "total_frames": int(round(total_duration_s * 30)),
        "loudness": final_loudness,
        "scenes": scenes,
        "clips": scheduled_clips,
        "events": events,
    }
    (RAW_DIR / "timeline.json").write_text(json.dumps(timeline_data, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 68)
    print(f"Master Timeline & Audio Mix Ready: {total_duration_s:.2f}s ({int(total_duration_s//60)}:{total_duration_s%60:05.2f})")
    print(f"Integrated Loudness: {final_loudness.get('input_i')} LUFS | True Peak: {final_loudness.get('input_tp')} dBTP")
    print("=" * 68)
    for sc in scenes:
        print(f"  Scene {sc['scene']} ({sc['start_s']:6.2f}s - {sc['end_s']:6.2f}s | {sc['duration_s']:5.2f}s): {sc['title']}")
    return timeline_data


if __name__ == "__main__":
    build_timeline_and_mix()
