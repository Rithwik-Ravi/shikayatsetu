# ShikayatSetu Automated Demo Video Pipeline (`video/README.md`)

This directory contains the fully automated, reproducible pipeline that generates the 1080p YC-style product demo video (`video/out/shikayatsetu_demo.mp4`), captions (`video/out/shikayatsetu_demo.srt`), thumbnail (`video/out/thumbnail.png`), and YouTube metadata (`video/out/youtube.txt`).

---

## 1. Rebuild With One Command

From the repository root:

```bash
bash video/build.sh
```

---

## 2. Tooling & Architecture Decisions

We inspected the environment and recorded the following tooling choices:

1. **Real Application Capture (`playwright-core` + Chromium at `1920x1080`)**:
   - Drives the live running ShikayatSetu FastAPI server at `http://127.0.0.1:3000`.
   - Uses `page.addInitScript` to inject a deterministic `SpeechRecognition` / `webkitSpeechRecognition` mock that streams interim words into `#transcript-log` timed to the synthesized user voice clips, then fires `onresult` so `web/voice.js` and `web/app.js` execute the real microphone code path.
   - Replaces `window.speechSynthesis.speak` with a hook that logs `{text, lang, t}` to `window.__spoken`.
   - Displays the mandatory honesty badge during Scene 3: *"Demo input: synthetic voice for a repeatable recording. Live microphone works in Chrome."*

2. **Motion Graphics, Captions & Compositing (Playwright 1080p DOM/CSS Stage + `ffmpeg-static`)**:
   - Rather than faking or redrawing the UI, motion graphics (cursor-aware zooms `1.22x–1.32x` with cubic-bezier easing, rule-ID highlight sweeps on `RBI-PRE-01`, `CPA-JUR-01`, and `INS-PRE-01`, animated custom cursor + click ripple, burned-in 42px captions, and bottom progress bar) are rendered directly around and on top of the live 1920x1080 app DOM and piped via `image2pipe` into `ffmpeg` (`libx264`, High profile, `yuv420p`, `30 fps`, `+faststart`).

3. **Offline Bundled Fonts (`@fontsource/inter` & `@fontsource/noto-sans-devanagari`)**:
   - Both Latin (`Inter`) and Devanagari (`Noto Sans Devanagari`) WOFF2 font files are bundled via `video/package.json` and embedded as base64 `@font-face` rules at capture time so Devanagari text (`शिकायत सेतु`, `हिन्दी`) never renders as empty boxes.

4. **Three Distinct Neural Voices (`edge-tts` + `video/tts_overrides.json`)**:
   - **Narrator (`en-IN`)**: `en-IN-NeerjaExpressiveNeural`
   - **User (`hi-IN` / Hinglish)**: `hi-IN-MadhurNeural` (using `video/tts_overrides.json` to feed Devanagari script to TTS for natural Indian prosody while streaming the app's exact Roman/English sample strings into the UI)
   - **App Spoken Replies & Read-Backs**: `hi-IN-SwaraNeural` (Hindi/Hinglish read-back confirmation) and `en-IN-PrabhatNeural` (English verdict readouts)

5. **Original Synthesized Audio Bed, SFX & Two-Pass `-16 LUFS` Mastering**:
   - Original low-passed ambient chord bed (`130.81 Hz + 196.00 Hz + 293.66 Hz`, low-passed at `380 Hz`) and subtle UI SFX (`tick`, `whoosh`, two-tone `chime`) are synthesized directly via `ffmpeg` `lavfi` (zero copyrighted audio).
   - Mixed at 48 kHz stereo and normalized with two-pass `ffmpeg loudnorm` (`I=-16:TP=-1.8:LRA=11`) to **-16.02 LUFS integrated** and **-1.80 dBTP true peak**.

---

## 3. Pipeline Files

- `video/build.sh` — Single-command end-to-end build script.
- `video/package.json` — Pins `@fontsource/inter`, `@fontsource/noto-sans-devanagari`, `playwright-core`, `ffmpeg-static`, and `ffprobe-static`.
- `video/tts_overrides.json` — Devanagari pronunciation mapping for Roman Hinglish user utterances.
- `video/pass1_and_tts.py` — Pass 1 dry-run against the app + `edge-tts` voice and word-boundary generation + `lavfi` SFX synthesis.
- `video/timeline_and_audio.py` — Schedules the 8 scenes, mixes speech + SFX + ambient bed, runs two-pass `loudnorm`, and writes `video/out/shikayatsetu_demo.srt` and `video/raw/repo_qr.png`.
- `video/pass2_render.js` — Pass 2 Playwright 1920x1080 real-app capture, motion compositing, H.264 MP4 encoding, and 1280x720 thumbnail generation.
- `video/quality_gate.py` — Verifies `ffprobe` stream specifications and builds visual contact sheets every 2 seconds and at scene boundaries.
- `video/notes.md` — YC launch video structure and pacing notes.
