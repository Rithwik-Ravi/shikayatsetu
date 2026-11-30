# ShikayatSetu Automated Demo Video Pipeline (`video/README.md`)

This directory contains the fully automated, reproducible pipeline that generates the 1080p YC-style product demo video (`video/out/shikayatsetu_demo.mp4`), captions (`video/out/shikayatsetu_demo.srt`), thumbnail (`video/out/thumbnail.png`), teleprompter script (`video/RECORD_ME.md`), and YouTube metadata (`video/out/youtube.txt`).

---

## 1. Rebuild With One Command

From the repository root:

```bash
# Default mode: uses human WAV/MP3 from video/voice/human/ per line if present, else neural TTS
bash video/build.sh --voice auto

# Force human recordings only where present, or force pure neural TTS:
bash video/build.sh --voice human
bash video/build.sh --voice tts
```

---

## 2. Story Arc (9 Beats, Target ~2:47)

1. **0:00–0:10 — Cold-open hook**: Off-white complaint form (`#FAF8F5`), physical `DISMISSED` rubber stamp (`#991B1B`) with paper-stamp foley, `"Not on the facts. On the forum."`
2. **0:10–0:33 — It really happens (the news)**: 4 typographic editorial cards citing verified primary articles from `docs/NEWS.md` (`ETV Bharat`, `Bar & Bench`, `Verdictum · Supreme Court`, `Verdictum · Delhi High Court`) with zero statistics.
3. **0:33–0:58 — Why we built it**: First-person founder story from `docs/WHY.md` in four short editorial lines, signed `Team Winnovators · Rithwik & Anuroop`.
4. **0:58–1:07 — Product reveal**: Hard cut to the live redesigned app at `http://localhost:3000`.
5. **1:07–1:47 — Demo A (Consumer refund + self-correction)**: Hinglish utterance with `62 hazaar... nahi nahi, 65 hazaar` strike-through, `WRONG FORUM` (`CPA-JUR-01`), spoken read-back confirmation, and Legal Notice + District Commission draft.
6. **1:47–2:09 — Demo B (Bank UPI debit)**: `BLOCKED` under `RBI-PRE-01` (RB-IOS 2026) and Step-1 bank grievance letter with 30-day wait reminder.
7. **2:09–2:24 — Demo C (Insurance claim)**: Step-1 already completed, `READY TO FILE` with the Insurance Ombudsman, downloadable complaint packet.
8. **2:24–2:39 — Why you can trust it**: Split view of the live `Rules and sources` page (`rules/rules.yaml`), the `14 of 15` held-out test evaluation scorecard (`eval/results.md`), and `docker compose up` with `● Local mode`.
9. **2:39–2:47 — Close**: Editorial end card (`"Built for people who talk before they type."`, `https://github.com/Rithwik-Ravi/shikayatsetu`, QR code, `Team Winnovators`).

---

## 3. Architecture & Production Standards

1. **4K Native Capture (`deviceScaleFactor: 2`) Downscaled via Lanczos**:
   - Playwright drives the live redesigned FastAPI app at `1920x1080` CSS pixels with `deviceScaleFactor: 2` (`3840x2160` physical pixels) and pipes lossless frames into `ffmpeg` (`scale=1920:1080:flags=lanczos`) for tack-sharp typography and borders.
2. **Design Parity (`web/tokens.css` & `web/fonts/`)**:
   - Motion cards, news citations, founder story slides, and burned-in captions use the exact same self-hosted WOFF2 fonts (`Instrument Serif`, `Inter`, `Noto Sans Devanagari`) and color tokens (`#FAF8F5`, `#1C1917`, `#B45309`, `#991B1B`, `#166534`) as the redesigned web app.
3. **4-Tier Per-Line Voice Engine + Vocal DSP Chain**:
   - Checks `video/voice/human/line_NN.wav` (Tier 1) -> ElevenLabs API if `ELEVENLABS_API_KEY` is set (Tier 2) -> Azure Speech SSML if `AZURE_SPEECH_KEY` is set (Tier 3) -> `edge-tts` with sentence-level rate (`0–4%`) and pitch (`±1Hz`) variation (Tier 4).
   - Generates candidate narrator previews (`en-IN-NeerjaExpressiveNeural`, `en-IN-PrabhatNeural`, `en-IN-NeerjaNeural`) in `video/voice/candidates/` for `line_01..line_03`.
   - Every voice clip passes through an `ffmpeg` Vocal DSP chain: 80 Hz high-pass, 2:1 compressor, de-esser at 6.5 kHz, +1.5 dB presence boost at 3 kHz, and short room reflection, followed by two-pass EBU R128 loudness normalization to **-16.0 LUFS** (`-1.8 dBTP` true peak).

---

## 4. Pipeline Files

- `video/RECORD_ME.md` — Numbered teleprompter script (`line_01..line_24`) for human voice drop-in.
- `video/build.sh` — Single-command end-to-end build script (`--voice auto|human|tts`).
- `video/pass1_and_tts.py` — Pass 1 dry-run against the app + 4-tier voice synthesis + Vocal DSP + foley generation.
- `video/timeline_and_audio.py` — Schedules the 9 beats, mixes speech + foley + `-28 LUFS` room tone, runs two-pass `loudnorm`, and writes `video/out/shikayatsetu_demo.srt`.
- `video/pass2_render.js` — Pass 2 Playwright `3840x2160 -> 1920x1080` real-app capture, motion compositing, H.264 MP4 encoding, and `1280x720` thumbnail generation.
- `video/quality_gate.py` — Automated gate (duration `160–175s`, streams, WPM `130–160`, pauses `<= 1.2s`, `-16 LUFS`) + 1-second contact sheet generator.
