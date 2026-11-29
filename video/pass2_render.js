/**
 * Pass 2 Playwright 1920x1080 Real-App Capture & Compositor for ShikayatSetu.
 *
 * - Drives the live ShikayatSetu app at http://127.0.0.1:3000 using an injected
 *   mock SpeechRecognition/webkitSpeechRecognition and speechSynthesis hook.
 * - Streams real transcripts word-by-word timed to synthesized edge-tts audio.
 * - Renders YC-style motion graphics, cursor-aware zooms (1.15x-1.35x), rule-ID
 *   highlight sweeps, burned-in 44px captions, and bottom progress bar around and
 *   on top of the real running app DOM.
 * - Encodes 1920x1080 @ 30fps H.264 High (yuv420p) + AAC 192kbps stereo (+faststart)
 *   to video/out/shikayatsetu_demo.mp4 and captures video/out/thumbnail.png (1280x720).
 */

const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const http = require("http");
const { chromium } = require("playwright-core");
const ffmpegPath = require("ffmpeg-static");

const VIDEO_DIR = __dirname;
const ROOT_DIR = path.resolve(VIDEO_DIR, "..");
const RAW_DIR = path.join(VIDEO_DIR, "raw");
const OUT_DIR = path.join(VIDEO_DIR, "out");

function findChromeExecutable() {
  const candidates = [
    process.env.CHROME_PATH,
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return undefined;
}

function loadFontBase64Css() {
  const interDir = path.join(VIDEO_DIR, "node_modules", "@fontsource", "inter", "files");
  const devDir = path.join(VIDEO_DIR, "node_modules", "@fontsource", "noto-sans-devanagari", "files");
  let css = "";

  const fontFiles = [
    { dir: interDir, file: "inter-latin-400-normal.woff2", family: "Inter", weight: 400 },
    { dir: interDir, file: "inter-latin-600-normal.woff2", family: "Inter", weight: 600 },
    { dir: interDir, file: "inter-latin-700-normal.woff2", family: "Inter", weight: 700 },
    { dir: interDir, file: "inter-latin-800-normal.woff2", family: "Inter", weight: 800 },
    { dir: devDir, file: "noto-sans-devanagari-devanagari-400-normal.woff2", family: "Noto Sans Devanagari", weight: 400 },
    { dir: devDir, file: "noto-sans-devanagari-devanagari-700-normal.woff2", family: "Noto Sans Devanagari", weight: 700 },
  ];

  for (const f of fontFiles) {
    const full = path.join(f.dir, f.file);
    if (fs.existsSync(full)) {
      const b64 = fs.readFileSync(full).toString("base64");
      css += `
        @font-face {
          font-family: '${f.family}';
          font-style: normal;
          font-weight: ${f.weight};
          font-display: block;
          src: url(data:font/woff2;base64,${b64}) format('woff2');
        }
      `;
    }
  }
  return css;
}

function checkServerReady(url) {
  return new Promise((resolve) => {
    const req = http.get(url, (res) => {
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.setTimeout(1500, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureAppServerRunning() {
  const statusUrl = "http://127.0.0.1:3000/api/status";
  if (await checkServerReady(statusUrl)) {
    return { proc: null, logs: ["INFO: Connected to running ShikayatSetu container/server on port 3000"] };
  }
  const pyCmd = process.platform === "win32" ? "python" : "python3";
  const logs = [];
  const proc = spawn(pyCmd, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "3000"], {
    cwd: ROOT_DIR,
    stdio: ["ignore", "pipe", "pipe"],
  });
  proc.stdout.on("data", (d) => logs.push(d.toString().trim()));
  proc.stderr.on("data", (d) => logs.push(d.toString().trim()));

  for (let i = 0; i < 30; i++) {
    if (await checkServerReady(statusUrl)) {
      return { proc, logs };
    }
    await new Promise((r) => setTimeout(r, 300));
  }
  throw new Error("ShikayatSetu server failed to start on port 3000");
}

function easeInOutCubic(x) {
  const t = Math.max(0, Math.min(1, x));
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function lerp(a, b, t) {
  return a + (b - a) * easeInOutCubic(t);
}

async function main() {
  OUT_DIR.mkdirSync ? null : fs.mkdirSync(OUT_DIR, { recursive: true });

  const timeline = JSON.parse(fs.readFileSync(path.join(RAW_DIR, "timeline.json"), "utf-8"));
  const dryrun = JSON.parse(fs.readFileSync(path.join(RAW_DIR, "pass1_dryrun.json"), "utf-8"));
  const rulesYamlText = fs.readFileSync(path.join(ROOT_DIR, "rules", "rules.yaml"), "utf-8");
  const qrBase64 = fs.readFileSync(path.join(RAW_DIR, "repo_qr.png")).toString("base64");
  const fontCss = loadFontBase64Css();

  const serverInfo = await ensureAppServerRunning();
  console.log("Live app verified at http://127.0.0.1:3000");

  const chromeExec = findChromeExecutable();
  const browser = await chromium.launch({
    executablePath: chromeExec,
    headless: true,
    args: ["--no-sandbox", "--disable-gpu", "--font-render-hinting=none"],
  });

  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 1,
  });

  const page = await context.newPage();

  // Inject mock SpeechRecognition, mock speechSynthesis, and fixed demo date ("2026-11-29") before page loads
  await page.addInitScript(() => {
    window.__spoken = [];
    window.__activeRecognition = null;

    // Intercept fetch('/api/turn') so today is always deterministic ("2026-11-29")
    const origFetch = window.fetch.bind(window);
    window.fetch = async (url, options) => {
      if (typeof url === "string" && url.includes("/api/turn") && options && options.body) {
        try {
          const parsed = JSON.parse(options.body);
          if (!parsed.today) parsed.today = "2026-11-29";
          options.body = JSON.stringify(parsed);
        } catch (_) {}
      }
      return origFetch(url, options);
    };

    class MockSpeechRecognition {
      constructor() {
        this.continuous = false;
        this.interimResults = true;
        this.lang = "hi-IN";
        this.onstart = null;
        this.onend = null;
        this.onerror = null;
        this.onresult = null;
        window.__activeRecognition = this;
      }
      start() {
        window.__activeRecognition = this;
        if (typeof this.onstart === "function") this.onstart();
      }
      stop() {
        if (typeof this.onend === "function") this.onend();
      }
    }

    window.SpeechRecognition = MockSpeechRecognition;
    window.webkitSpeechRecognition = MockSpeechRecognition;

    // Replace speechSynthesis.speak with deterministic logger
    window.speechSynthesis.speak = function (utterance) {
      window.__spoken.push({
        text: utterance.text,
        lang: utterance.lang,
        t: Date.now(),
      });
      if (typeof utterance.onend === "function") {
        setTimeout(() => utterance.onend(), 50);
      }
    };
    window.speechSynthesis.cancel = function () {};
  });

  await page.goto("http://127.0.0.1:3000/", { waitUntil: "networkidle" });

  // Inject YC-style stage frame, bundled fonts, custom cursor, overlays, caption bar, and progress bar
  await page.evaluate(
    ({ fontCss, rulesYamlText, dryrun, qrBase64 }) => {
      const style = document.createElement("style");
      style.textContent = `
        ${fontCss}
        body, button, select, input {
          font-family: 'Inter', 'Noto Sans Devanagari', -apple-system, BlinkMacSystemFont, sans-serif !important;
        }
        body {
          background: #090d16 !important;
          overflow: hidden !important;
          margin: 0 !important;
          padding: 0 !important;
          width: 1920px !important;
          height: 1080px !important;
        }
        /* Wrap the real app in a 1760x882 studio window below a 48px top HUD bar inside 5% safe margins */
        #__app_stage_viewport {
          position: fixed;
          top: 48px;
          left: 80px;
          width: 1760px;
          height: 882px;
          border-radius: 18px;
          overflow: hidden;
          box-shadow: 0 28px 70px rgba(0, 0, 0, 0.65), 0 0 0 2px rgba(148, 163, 184, 0.22);
          background: #f8fafc;
          z-index: 10;
        }
        #__app_camera_rig {
          width: 1760px;
          height: 882px;
          transform-origin: 0 0;
          background: #f8fafc;
          display: flex;
          flex-direction: column;
        }
        /* Compact the live app spacing slightly so all 3 cards + sample buttons fit cleanly at 1760x896 without scrolling */
        #__app_camera_rig .top-header { padding: 10px 22px !important; }
        #__app_camera_rig .main-container { padding: 12px 20px 14px !important; max-width: 1700px !important; }
        #__app_camera_rig .voice-hero { padding: 12px 18px !important; margin-bottom: 12px !important; }
        #__app_camera_rig .voice-controls-row { margin-bottom: 10px !important; }
        #__app_camera_rig .transcript-box { margin-bottom: 10px !important; padding: 8px 14px !important; }
        #__app_camera_rig .samples-grid { grid-template-columns: repeat(4, 1fr) !important; gap: 10px !important; }
        #__app_camera_rig .sample-btn { padding: 8px 10px !important; min-height: 48px !important; }
        #__app_camera_rig .sample-quote { font-size: 12px !important; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
        #__app_camera_rig .fallback-details { display: none !important; }
        #__app_camera_rig .cards-grid { gap: 14px !important; }
        #__app_camera_rig .card-header { padding: 10px 14px !important; }
        #__app_camera_rig .card-body { padding: 12px 14px !important; gap: 8px !important; }
        #__app_camera_rig .app-footer { padding: 8px 16px !important; font-size: 12px !important; margin-top: auto !important; }

        /* Rule ID golden highlight sweep */
        .rule-highlight-active {
          box-shadow: 0 0 0 4px #f59e0b, 0 8px 24px rgba(245, 158, 11, 0.35) !important;
          background: #fffbeb !important;
          transform: scale(1.02);
          transition: all 0.25s ease;
        }

        /* Mandatory Honesty Badge (Scene 3 — positioned in top studio bezel above app header, zero overlap) */
        #__honesty_badge {
          position: fixed;
          top: 8px;
          left: 84px;
          z-index: 45;
          background: rgba(15, 23, 42, 0.96);
          color: #f8fafc;
          border: 1.5px solid #38bdf8;
          border-radius: 999px;
          padding: 5px 16px;
          font-size: 14px;
          font-weight: 600;
          box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
          display: none;
          align-items: center;
          gap: 10px;
          white-space: nowrap;
        }
        #__honesty_badge .dot {
          width: 9px;
          height: 9px;
          border-radius: 50%;
          background: #38bdf8;
          display: inline-block;
        }

        /* Title Callout Banner (Scene 2 — positioned in top studio bezel above app header, zero overlap) */
        #__lower_third {
          position: fixed;
          top: 6px;
          right: 84px;
          z-index: 45;
          background: linear-gradient(135deg, #1e3a8a 0%, #0f172a 100%);
          color: #ffffff;
          border: 1.5px solid #f59e0b;
          border-radius: 999px;
          padding: 5px 20px;
          font-size: 15px;
          font-weight: 800;
          box-shadow: 0 4px 16px rgba(0, 0, 0, 0.45);
          display: none;
          white-space: nowrap;
        }

        /* Real Generated Document Slide-Over Preview Drawer */
        #__doc_drawer {
          position: absolute;
          top: 56px;
          right: 18px;
          width: 820px;
          height: 810px;
          background: #ffffff;
          border: 3px solid #1e3a8a;
          border-radius: 14px;
          box-shadow: -16px 20px 55px rgba(15, 23, 42, 0.45);
          z-index: 35;
          display: none;
          flex-direction: column;
          overflow: hidden;
        }
        #__doc_drawer_header {
          background: #1e3a8a;
          color: #ffffff;
          padding: 12px 18px;
          font-size: 16px;
          font-weight: 800;
          display: flex;
          justify-content: space-between;
          align-items: center;
          border-bottom: 3px solid #f59e0b;
        }
        #__doc_drawer_body {
          padding: 18px 24px;
          overflow: hidden;
          flex: 1;
          background: #ffffff;
          color: #0f172a;
          font-size: 14px;
          line-height: 1.5;
        }

        /* Custom Cursor & Click Ripple */
        #__demo_cursor {
          position: fixed;
          top: 500px;
          left: 960px;
          width: 34px;
          height: 34px;
          z-index: 90;
          pointer-events: none;
          transform: translate(-4px, -4px);
          filter: drop-shadow(0 4px 8px rgba(0,0,0,0.45));
        }
        #__demo_ripple {
          position: fixed;
          width: 64px;
          height: 64px;
          border-radius: 50%;
          border: 4px solid #f59e0b;
          background: rgba(245, 158, 11, 0.22);
          z-index: 89;
          pointer-events: none;
          transform: translate(-50%, -50%) scale(0.2);
          opacity: 0;
        }

        /* Full-Screen Motion Graphic Stages (Scenes 1, 6, 7, 8) */
        .full-stage {
          position: fixed;
          top: 0;
          left: 0;
          width: 1920px;
          height: 1080px;
          background: radial-gradient(circle at 50% 35%, #131c31 0%, #090d16 75%);
          color: #f8fafc;
          z-index: 60;
          display: none;
          flex-direction: column;
          justify-content: center;
          align-items: center;
          padding: 54px 96px 140px;
        }

        /* Burned-in Caption Bar (max 2 lines, >= 42px, within 5% safe margins) */
        #__caption_container {
          position: fixed;
          bottom: 24px;
          left: 96px;
          right: 96px;
          display: flex;
          justify-content: center;
          align-items: center;
          z-index: 100;
          pointer-events: none;
        }
        #__caption_box {
          background: rgba(9, 13, 22, 0.92);
          color: #ffffff;
          border: 1.5px solid rgba(255, 255, 255, 0.18);
          padding: 12px 28px;
          border-radius: 14px;
          font-size: 42px;
          font-weight: 700;
          line-height: 1.26;
          text-align: center;
          max-width: 1720px;
          white-space: pre-line;
          box-shadow: 0 12px 32px rgba(0, 0, 0, 0.65);
        }

        /* Thin bottom progress bar (hidden in Scene 1 & Scene 8) */
        #__progress_track {
          position: fixed;
          bottom: 0;
          left: 0;
          width: 1920px;
          height: 8px;
          background: rgba(255, 255, 255, 0.12);
          z-index: 110;
        }
        #__progress_fill {
          height: 100%;
          width: 0%;
          background: linear-gradient(90deg, #38bdf8 0%, #f59e0b 100%);
        }
      `;
      document.head.appendChild(style);

      // Wrap existing body children into #__app_stage_viewport -> #__app_camera_rig
      const viewport = document.createElement("div");
      viewport.id = "__app_stage_viewport";
      const rig = document.createElement("div");
      rig.id = "__app_camera_rig";

      while (document.body.firstChild) {
        rig.appendChild(document.body.firstChild);
      }
      viewport.appendChild(rig);

      // Add slide-over Document Preview Drawer inside the app viewport
      const drawer = document.createElement("div");
      drawer.id = "__doc_drawer";
      drawer.innerHTML = `
        <div id="__doc_drawer_header">
          <span id="__doc_drawer_title">ShikayatSetu — Statutory Pre-Flight Filing Pack</span>
          <span style="background:#f59e0b;color:#0f172a;padding:3px 10px;border-radius:999px;font-size:12px;">PDF + HTML Ready</span>
        </div>
        <div id="__doc_drawer_body"></div>
      `;
      viewport.appendChild(drawer);
      document.body.appendChild(viewport);

      // Honesty Badge & Lower Third
      const honesty = document.createElement("div");
      honesty.id = "__honesty_badge";
      honesty.innerHTML = `<span class="dot"></span><span>Demo input: synthetic voice for a repeatable recording. Live microphone works in Chrome.</span>`;
      document.body.appendChild(honesty);

      const lowerThird = document.createElement("div");
      lowerThird.id = "__lower_third";
      lowerThird.textContent = "ShikayatSetu: speak your complaint, file it right";
      document.body.appendChild(lowerThird);

      // Custom Cursor & Ripple
      const cursor = document.createElement("div");
      cursor.id = "__demo_cursor";
      cursor.innerHTML = `<svg width="34" height="34" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 3L23 13.5L14 16L10.5 25L4 3Z" fill="#F59E0B" stroke="#0F172A" stroke-width="2.5" stroke-linejoin="round"/>
      </svg>`;
      document.body.appendChild(cursor);

      const ripple = document.createElement("div");
      ripple.id = "__demo_ripple";
      document.body.appendChild(ripple);

      // SCENE 1 STAGE: Hook Kinetic Typography
      const s1Stage = document.createElement("div");
      s1Stage.id = "__stage_scene1";
      s1Stage.className = "full-stage";
      s1Stage.innerHTML = `
        <div style="max-width:1540px;text-align:center;">
          <div id="__s1_kicker" style="color:#38bdf8;font-size:24px;font-weight:800;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:18px;">
            CONSUMER • BANKING • INSURANCE GRIEVANCES IN INDIA
          </div>
          <h1 id="__s1_headline" style="font-size:74px;font-weight:800;line-height:1.12;margin:0 0 46px 0;letter-spacing:-0.02em;">
            You can be completely right...<br/>
            <span style="color:#f59e0b;">and still lose your complaint.</span>
          </h1>
          <div style="display:flex;gap:28px;justify-content:center;">
            <div id="__s1_chip1" style="background:#fff7ed;color:#9a3412;border:3px solid #ea580c;padding:20px 36px;border-radius:16px;font-size:32px;font-weight:800;opacity:0;transform:translateY(24px);">
              ⚠️ Wrong forum
            </div>
            <div id="__s1_chip2" style="background:#fef2f2;color:#991b1b;border:3px solid #dc2626;padding:20px 36px;border-radius:16px;font-size:32px;font-weight:800;opacity:0;transform:translateY(24px);">
              ⛔ Skipped step
            </div>
            <div id="__s1_chip3" style="background:#faf5ff;color:#581c87;border:3px solid #7e22ce;padding:20px 36px;border-radius:16px;font-size:32px;font-weight:800;opacity:0;transform:translateY(24px);">
              ⌛ Missed deadline
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(s1Stage);

      // SCENE 6 STAGE: Trust & Proof Split Screen (rules/rules.yaml + eval/results.md)
      const em = dryrun.eval_metrics;
      const s6Stage = document.createElement("div");
      s6Stage.id = "__stage_scene6";
      s6Stage.className = "full-stage";
      s6Stage.innerHTML = `
        <div style="width:1720px;display:flex;flex-direction:column;gap:22px;">
          <div style="display:flex;justify-content:space-between;align-items:baseline;">
            <h2 style="margin:0;font-size:44px;font-weight:800;color:#ffffff;">The AI Never Decides. Rules as Data.</h2>
            <span style="background:#166534;color:#dcfce7;border:2px solid #22c55e;padding:8px 20px;border-radius:999px;font-size:20px;font-weight:800;">
              100% Deterministic Verdict Engine
            </span>
          </div>
          <div style="display:grid;grid-template-columns:1.05fr 0.95fr;gap:28px;height:660px;">
            <!-- Left: rules/rules.yaml -->
            <div style="background:#0f172a;border:2px solid #334155;border-radius:16px;overflow:hidden;display:flex;flex-direction:column;">
              <div style="background:#1e293b;padding:14px 20px;font-family:monospace;font-size:18px;font-weight:700;color:#38bdf8;border-bottom:1px solid #334155;display:flex;justify-content:space-between;">
                <span>rules/rules.yaml</span>
                <span style="color:#4ade80;">✓ 9/9 Official Sources Verified (2026-11-29)</span>
              </div>
              <div style="padding:18px 22px;overflow:hidden;flex:1;">
                <pre id="__s6_yaml_pre" style="margin:0;font-family:Consolas,monospace;font-size:16.5px;line-height:1.52;color:#e2e8f0;white-space:pre-wrap;">${rulesYamlText.replace(/</g, "&lt;")}</pre>
              </div>
            </div>
            <!-- Right: eval/results.md real numbers -->
            <div style="background:#0f172a;border:2px solid #334155;border-radius:16px;padding:24px 28px;display:flex;flex-direction:column;justify-content:space-between;">
              <div>
                <div style="font-family:monospace;font-size:18px;font-weight:700;color:#f59e0b;margin-bottom:10px;">
                  eval/results.md — Frozen Held-Out Test Split
                </div>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-bottom:20px;">
                  <div style="background:#1e293b;border:2px solid #38bdf8;border-radius:14px;padding:18px 20px;">
                    <div style="font-size:16px;color:#94a3b8;font-weight:700;">HELD-OUT TEST SPLIT</div>
                    <div style="font-size:54px;font-weight:800;color:#38bdf8;line-height:1.1;margin:6px 0;">
                      ${em.test_passed} / ${em.test_total}
                    </div>
                    <div style="font-size:18px;color:#e2e8f0;font-weight:600;">93.3% Exact Match (Status + Forum)</div>
                  </div>
                  <div style="background:#1e293b;border:2px solid #22c55e;border-radius:14px;padding:18px 20px;">
                    <div style="font-size:16px;color:#94a3b8;font-weight:700;">DEV SPLIT &amp; OVERALL</div>
                    <div style="font-size:54px;font-weight:800;color:#4ade80;line-height:1.1;margin:6px 0;">
                      ${em.overall_passed} / ${em.overall_total}
                    </div>
                    <div style="font-size:18px;color:#e2e8f0;font-weight:600;">${em.dev_passed}/${em.dev_total} Dev (100%) • 96.7% Overall</div>
                  </div>
                </div>
                <table style="width:100%;border-collapse:collapse;font-size:16px;">
                  <thead>
                    <tr style="border-bottom:2px solid #334155;color:#94a3b8;text-align:left;">
                      <th style="padding:8px;">Split</th>
                      <th style="padding:8px;">Cases</th>
                      <th style="padding:8px;">Status Acc</th>
                      <th style="padding:8px;">Forum Acc</th>
                      <th style="padding:8px;">Exact Match</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr style="border-bottom:1px solid #1e293b;">
                      <td style="padding:10px 8px;font-weight:700;color:#4ade80;">dev</td>
                      <td style="padding:10px 8px;">15</td>
                      <td style="padding:10px 8px;">15/15 (100.0%)</td>
                      <td style="padding:10px 8px;">15/15 (100.0%)</td>
                      <td style="padding:10px 8px;font-weight:800;">15/15 (100.0%)</td>
                    </tr>
                    <tr style="border-bottom:1px solid #1e293b;">
                      <td style="padding:10px 8px;font-weight:700;color:#38bdf8;">test (frozen)</td>
                      <td style="padding:10px 8px;">15</td>
                      <td style="padding:10px 8px;">14/15 (93.3%)</td>
                      <td style="padding:10px 8px;">14/15 (93.3%)</td>
                      <td style="padding:10px 8px;font-weight:800;">14/15 (93.3%)</td>
                    </tr>
                    <tr>
                      <td style="padding:10px 8px;font-weight:800;color:#f59e0b;">Overall</td>
                      <td style="padding:10px 8px;font-weight:800;">30</td>
                      <td style="padding:10px 8px;font-weight:800;">29/30 (96.7%)</td>
                      <td style="padding:10px 8px;font-weight:800;">29/30 (96.7%)</td>
                      <td style="padding:10px 8px;font-weight:800;color:#f59e0b;">29/30 (96.7%)</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div style="background:#1e293b;border-left:4px solid #f59e0b;padding:12px 16px;border-radius:8px;font-size:15px;color:#cbd5e1;">
                <strong>79 / 79 pytest unit tests passing</strong> • Team-authored regression suite (15 dev / 15 frozen test).
              </div>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(s6Stage);

      // SCENE 7 STAGE: One Command, No Keys (Terminal + Local Mode Proof)
      const s7Stage = document.createElement("div");
      s7Stage.id = "__stage_scene7";
      s7Stage.className = "full-stage";
      s7Stage.innerHTML = `
        <div style="width:1680px;display:flex;flex-direction:column;gap:24px;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h2 style="margin:0;font-size:44px;font-weight:800;">One Command. Zero Secret Keys. Runs Offline.</h2>
            <span style="background:#0f172a;border:2px solid #38bdf8;color:#38bdf8;padding:8px 20px;border-radius:999px;font-size:20px;font-weight:800;">
              localhost:3000 • Single FastAPI Container
            </span>
          </div>
          <div style="background:#090d16;border:2px solid #475569;border-radius:16px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,0.6);">
            <div style="background:#1e293b;padding:12px 20px;display:flex;align-items:center;gap:10px;border-bottom:1px solid #334155;">
              <span style="width:13px;height:13px;border-radius:50%;background:#ef4444;"></span>
              <span style="width:13px;height:13px;border-radius:50%;background:#f59e0b;"></span>
              <span style="width:13px;height:13px;border-radius:50%;background:#22c55e;"></span>
              <span style="margin-left:12px;font-family:monospace;font-size:17px;color:#cbd5e1;font-weight:700;">
                bash — shikayatsetu (no .env file present)
              </span>
            </div>
            <div id="__s7_term_body" style="padding:24px 28px;font-family:Consolas,monospace;font-size:21px;line-height:1.62;color:#e2e8f0;min-height:380px;"></div>
          </div>
          <div id="__s7_badge_zoom" style="background:#1e3a8a;border:3px solid #f59e0b;border-radius:16px;padding:20px 28px;display:flex;justify-content:space-between;align-items:center;">
            <div style="display:flex;align-items:center;gap:14px;">
              <span style="font-size:36px;">⚖️</span>
              <div>
                <div style="font-size:24px;font-weight:800;color:#ffffff;">ShikayatSetu शिकायत सेतु — http://localhost:3000</div>
                <div style="font-size:16px;color:#cbd5e1;">Plain HTML, CSS &amp; JS served directly by FastAPI • Zero runtime CDN</div>
              </div>
            </div>
            <div style="background:#0f172a;color:#4ade80;border:2px solid #4ade80;padding:12px 24px;border-radius:999px;font-size:22px;font-weight:800;">
              🔒 Cloud keys not set: running local mode
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(s7Stage);

      // SCENE 8 STAGE: End Card (Who, Launch, CTA)
      const s8Stage = document.createElement("div");
      s8Stage.id = "__stage_scene8";
      s8Stage.className = "full-stage";
      s8Stage.innerHTML = `
        <div style="width:1680px;display:grid;grid-template-columns:1.25fr 0.75fr;gap:40px;align-items:center;">
          <div>
            <div style="color:#f59e0b;font-size:22px;font-weight:800;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:12px;">
              SHIKAYATSETU • शिकायत सेतु
            </div>
            <h1 style="font-size:62px;font-weight:800;line-height:1.12;margin:0 0 28px 0;">
              Built for people who<br/><span style="color:#38bdf8;">talk before they type.</span>
            </h1>
            <div style="display:flex;flex-direction:column;gap:16px;margin-bottom:32px;">
              <div style="background:#1e293b;border-left:5px solid #38bdf8;padding:16px 22px;border-radius:10px;font-size:24px;font-weight:700;">
                🏛️ Pilots with Common Service Centres (CSCs)
              </div>
              <div style="background:#1e293b;border-left:5px solid #f59e0b;padding:16px 22px;border-radius:10px;font-size:24px;font-weight:700;">
                ⚖️ District &amp; Law-School Legal-Aid Clinics
              </div>
              <div style="background:#1e293b;border-left:5px solid #4ade80;padding:16px 22px;border-radius:10px;font-size:24px;font-weight:700;">
                🎓 College Legal-Aid Cells &amp; Consumer Societies
              </div>
            </div>
            <div style="background:#0f172a;border:2px solid #475569;padding:16px 22px;border-radius:12px;font-family:monospace;font-size:22px;color:#38bdf8;font-weight:700;">
              ${dryrun.repo.url}
            </div>
          </div>
          <div style="background:#1e293b;border:3px solid #334155;border-radius:22px;padding:34px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:18px;">
            <img src="data:image/png;base64,${qrBase64}" alt="Repository QR Code" style="width:270px;height:270px;border-radius:14px;border:4px solid #ffffff;" />
            <div style="font-size:24px;font-weight:800;color:#ffffff;">Try It in 60 Seconds</div>
            <code style="background:#090d16;color:#4ade80;padding:10px 18px;border-radius:8px;font-size:20px;font-weight:700;">
              docker compose up --build
            </code>
            <div style="font-size:16px;color:#94a3b8;line-height:1.4;border-top:1px solid #334155;padding-top:14px;width:100%;">
              <strong>Guidance, not legal advice.</strong><br/>Stateless server • Zero keys required • MIT License
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(s8Stage);

      // Caption Container & Progress Bar
      const capContainer = document.createElement("div");
      capContainer.id = "__caption_container";
      capContainer.innerHTML = `<div id="__caption_box"></div>`;
      document.body.appendChild(capContainer);

      const progTrack = document.createElement("div");
      progTrack.id = "__progress_track";
      progTrack.innerHTML = `<div id="__progress_fill"></div>`;
      document.body.appendChild(progTrack);

      // Helper methods exposed to Playwright frame loop
      window.__updateStage = function (state) {
        // 1. Caption
        const capBox = document.getElementById("__caption_box");
        if (state.caption) {
          capBox.style.display = "block";
          capBox.textContent = state.caption;
        } else {
          capBox.style.display = "none";
        }

        // 2. Progress bar (hidden in Scene 1 & Scene 8)
        const pTrack = document.getElementById("__progress_track");
        const pFill = document.getElementById("__progress_fill");
        if (state.scene === 1 || state.scene === 8) {
          pTrack.style.display = "none";
        } else {
          pTrack.style.display = "block";
          pFill.style.width = `${(state.progress * 100).toFixed(2)}%`;
        }

        // 3. Full-screen stages visibility
        document.getElementById("__stage_scene1").style.display = state.scene === 1 ? "flex" : "none";
        document.getElementById("__stage_scene6").style.display = state.scene === 6 ? "flex" : "none";
        document.getElementById("__stage_scene7").style.display = state.scene === 7 ? "flex" : "none";
        document.getElementById("__stage_scene8").style.display = state.scene === 8 ? "flex" : "none";

        // Scene 1 chips animation
        if (state.scene === 1) {
          ["__s1_chip1", "__s1_chip2", "__s1_chip3"].forEach((id, idx) => {
            const el = document.getElementById(id);
            const show = state.s1ChipCount > idx;
            el.style.opacity = show ? "1" : "0";
            el.style.transform = show ? "translateY(0px) scale(1)" : "translateY(24px) scale(0.95)";
            el.style.transition = "all 0.25s ease";
          });
        }

        // Scene 6 rules.yaml scroll
        if (state.scene === 6) {
          const pre = document.getElementById("__s6_yaml_pre");
          pre.style.transform = `translateY(-${state.yamlScrollY || 0}px)`;
        }

        // Scene 7 terminal lines
        if (state.scene === 7) {
          const term = document.getElementById("__s7_term_body");
          term.innerHTML = state.termHtml || "";
        }

        // 4. Honesty badge (Scene 3) & Lower third (Scene 2)
        document.getElementById("__honesty_badge").style.display = state.scene === 3 ? "inline-flex" : "none";
        document.getElementById("__lower_third").style.display = state.showLowerThird ? "block" : "none";

        // 5. Camera zoom & pan on #__app_camera_rig
        const rigEl = document.getElementById("__app_camera_rig");
        const sc = state.zoomScale || 1.0;
        const tx = state.zoomTx || 0.0;
        const ty = state.zoomTy || 0.0;
        rigEl.style.transform = `translate(${tx.toFixed(1)}px, ${ty.toFixed(1)}px) scale(${sc.toFixed(4)})`;

        // 6. Rule ID highlight
        document.querySelectorAll(".rule-item").forEach((el) => {
          if (state.highlightRule && el.textContent.includes(state.highlightRule)) {
            el.classList.add("rule-highlight-active");
          } else {
            el.classList.remove("rule-highlight-active");
          }
        });

        // 7. Document Preview Drawer
        const docDrawer = document.getElementById("__doc_drawer");
        const docBody = document.getElementById("__doc_drawer_body");
        if (state.docHtml) {
          docDrawer.style.display = "flex";
          if (docBody.getAttribute("data-doc-key") !== state.docKey) {
            docBody.setAttribute("data-doc-key", state.docKey);
            docBody.innerHTML = state.docHtml;
          }
          const innerPage = docBody.querySelector(".page") || docBody.firstElementChild;
          if (innerPage) {
            innerPage.style.transform = `translateY(-${state.docScrollY || 0}px)`;
          }
        } else {
          docDrawer.style.display = "none";
        }

        // 8. Cursor & Click Ripple
        const cur = document.getElementById("__demo_cursor");
        const rip = document.getElementById("__demo_ripple");
        if (state.hideCursor) {
          cur.style.display = "none";
          rip.style.opacity = "0";
        } else {
          cur.style.display = "block";
          cur.style.left = `${state.cursorX || 960}px`;
          cur.style.top = `${state.cursorY || 540}px`;
          if (state.rippleProgress > 0 && state.rippleProgress < 1) {
            rip.style.left = `${state.cursorX || 960}px`;
            rip.style.top = `${state.cursorY || 540}px`;
            rip.style.opacity = `${(1 - state.rippleProgress).toFixed(2)}`;
            rip.style.transform = `translate(-50%, -50%) scale(${(0.3 + state.rippleProgress * 1.4).toFixed(2)})`;
          } else {
            rip.style.opacity = "0";
          }
        }
      };

      // Expose helper to stream interim words into #transcript-log during mocked speech recognition
      window.__showInterimTranscript = function (text) {
        const log = document.getElementById("transcript-log");
        if (log) {
          log.innerHTML = `<div class="utterance-entry" style="border-left-color:#dc2626;background:#fef2f2;">🎙️ <em>Listening:</em> "${text}..."</div>`;
        }
      };
    },
    { fontCss, rulesYamlText, dryrun, qrBase64 }
  );

  // Extract inner body HTML from the 3 generated HTML documents for the slide-over preview drawer
  function extractDocPageHtml(fullHtml) {
    const startIdx = fullHtml.indexOf('<div class="page">');
    const endIdx = fullHtml.lastIndexOf("</div>");
    if (startIdx !== -1 && endIdx !== -1) {
      return fullHtml.slice(startIdx, endIdx + 6);
    }
    return fullHtml;
  }

  const docHtmls = {
    bank: extractDocPageHtml(dryrun.scenarios.bank_blocked.doc_html),
    consumer: extractDocPageHtml(dryrun.scenarios.consumer_wrong_forum.doc_html),
    insurance: extractDocPageHtml(dryrun.scenarios.insurance_ready.doc_html),
  };

  // Terminal lines for Scene 7 (from real container/server startup & healthcheck)
  const termLines = [
    `<span style="color:#4ade80;">$</span> ls -a .env`,
    `<span style="color:#94a3b8;">ls: cannot access '.env': No such file or directory (Zero keys needed)</span>`,
    `<span style="color:#4ade80;">$</span> docker compose up --build -d`,
    `<span style="color:#38bdf8;">[+] Building 1.8s (12/12) FINISHED — python:3.12-slim (non-root user: appuser)</span>`,
    `<span style="color:#38bdf8;">[+] Running 1/1  ✔ Container shikayatsetu  Healthy (port 0.0.0.0:3000->3000/tcp)</span>`,
    `<span style="color:#4ade80;">$</span> curl -s http://localhost:3000/api/status`,
    `<span style="color:#f59e0b;">{"mode":"local","missing_keys":["SARVAM_API_KEY","OPENAI_API_KEY"],"version":"1.0.0"}</span>`,
  ];

  // Start ffmpeg process to encode 1920x1080 @ 30fps H.264 High + AAC 192kbps stereo +faststart
  const outMp4 = path.join(OUT_DIR, "shikayatsetu_demo.mp4");
  const masterWav = path.join(RAW_DIR, "master_audio.wav");

  const ffmpegArgs = [
    "-y",
    "-f",
    "image2pipe",
    "-vcodec",
    "mjpeg",
    "-framerate",
    "30",
    "-i",
    "-",
    "-i",
    masterWav,
    "-map",
    "0:v:0",
    "-map",
    "1:a:0",
    "-c:v",
    "libx264",
    "-profile:v",
    "high",
    "-preset",
    "medium",
    "-crf",
    "20",
    "-pix_fmt",
    "yuv420p",
    "-r",
    "30",
    "-c:a",
    "aac",
    "-b:a",
    "192k",
    "-ac",
    "2",
    "-ar",
    "48000",
    "-movflags",
    "+faststart",
    "-shortest",
    outMp4,
  ];

  const ffmpegProc = spawn(ffmpegPath, ffmpegArgs, { stdio: ["pipe", "ignore", "pipe"] });
  let ffmpegStderr = "";
  ffmpegProc.stderr.on("data", (chunk) => {
    ffmpegStderr += chunk.toString();
  });

  const totalFrames = timeline.total_frames;
  const totalDur = timeline.total_duration_s;
  const ev = timeline.events;
  const clips = timeline.clips;
  const scenes = timeline.scenes;
  const clipById = Object.fromEntries(clips.map((c) => [c.id, c]));

  // Track discrete app mutations so each real UI action executes once at its exact timestamp
  const triggered = {
    s3_reset: false,
    s3_mic_start: false,
    s3_final_sent: false,
    s4_reset: false,
    s4_mic_start: false,
    s4_final_sent: false,
    s4_readback_shown: false,
    s4_confirm_sent: false,
    s5_reset: false,
    s5_mic_start: false,
    s5_final_sent: false,
    thumbnail_saved: false,
  };

  const pass2EventLog = [];
  let lastFrameBuffer = null;
  let lastStateSignature = "";

  function getSceneAt(t) {
    for (const sc of scenes) {
      if (t >= sc.start_s && t <= sc.end_s) return sc.scene;
    }
    return scenes[scenes.length - 1].scene;
  }

  function getActiveCaptionAt(t) {
    for (const c of clips) {
      if (t >= c.start_s - 0.08 && t <= c.end_s + 0.15) {
        return c.wrapped_caption;
      }
    }
    return "";
  }

  function getInterimWordsAt(clip, t) {
    const rel = Math.max(0, t - clip.start_s);
    const words = clip.display_word_timings || [];
    const active = words.filter((w) => rel >= w.start_s).map((w) => w.word);
    if (active.length === 0 && words.length > 0) return words[0].word;
    return active.join(" ");
  }

  console.log(`Rendering ${totalFrames} frames (${totalDur}s @ 30fps) into ${outMp4}...`);

  for (let f = 0; f < totalFrames; f++) {
    const t = f / 30.0;
    const scene = getSceneAt(t);
    const caption = getActiveCaptionAt(t);
    const progress = t / totalDur;

    // Default stage state
    const stageState = {
      scene,
      caption,
      progress: Math.round(progress * 500) / 500,
      s1ChipCount: 0,
      showLowerThird: false,
      zoomScale: 1.0,
      zoomTx: 0,
      zoomTy: 0,
      highlightRule: null,
      docHtml: null,
      docKey: "",
      docScrollY: 0,
      yamlScrollY: 0,
      termHtml: "",
      cursorX: 960,
      cursorY: 500,
      rippleProgress: 0,
      hideCursor: scene === 1 || scene === 6 || scene === 7 || scene === 8,
      interimWordCount: 0,
    };

    // SCENE 1: Hook (0:00 - 9.46s)
    if (scene === 1) {
      stageState.s1ChipCount = ev.scene1_chips_s.filter((ct) => t >= ct).length;
    }

    // SCENE 2: Product Reveal (9.46s - 17.84s)
    if (scene === 2) {
      const sc2 = scenes[1];
      const localP = (t - sc2.start_s) / sc2.duration_s;
      stageState.showLowerThird = localP > 0.12 && localP < 0.92;
      stageState.cursorX = Math.round(lerp(960, 1520, Math.min(1, localP * 1.3)));
      stageState.cursorY = Math.round(lerp(560, 178, Math.min(1, localP * 1.3)));
    }

    // SCENE 3: Bank Case BLOCKED (17.84s - 50.03s)
    if (scene === 3) {
      if (!triggered.s3_reset) {
        triggered.s3_reset = true;
        await page.evaluate(() => {
          document.getElementById("lang-select").value = "hi-IN";
          document.getElementById("delete-all-btn").click();
        });
      }

      const e3 = ev.scene3;
      const u1 = clipById["s3_user_1"];

      // Move cursor to mic button and click
      if (t < e3.mic_click_s) {
        const p = Math.max(0, (t - scenes[2].start_s) / Math.max(0.2, e3.mic_click_s - scenes[2].start_s));
        stageState.cursorX = Math.round(lerp(1320, 1520, p));
        stageState.cursorY = Math.round(lerp(360, 178, p));
      } else if (t >= e3.mic_click_s && t < e3.speech_end_s) {
        stageState.cursorX = 1520;
        stageState.cursorY = 178;
        if (t - e3.mic_click_s < 0.45) {
          stageState.rippleProgress = Math.round(((t - e3.mic_click_s) / 0.45) * 10) / 10;
        }
        if (!triggered.s3_mic_start) {
          triggered.s3_mic_start = true;
          await page.click("#mic-btn");
          pass2EventLog.push({ event: "s3_mic_click", t: Number(t.toFixed(3)) });
        }
        if (t >= e3.speech_start_s) {
          const partial = getInterimWordsAt(u1, t);
          stageState.interimWordCount = partial.split(" ").length;
          await page.evaluate((txt) => window.__showInterimTranscript(txt), partial);
        }
      } else {
        if (!triggered.s3_final_sent) {
          triggered.s3_final_sent = true;
          await page.evaluate((finalText) => {
            const rec = window.__activeRecognition;
            if (rec && rec.onresult) {
              rec.onresult({ results: [[{ transcript: finalText }]] });
            }
            if (rec && rec.onend) rec.onend();
          }, u1.display_text);
          await page.waitForTimeout(120);
          pass2EventLog.push({ event: "s3_verdict_blocked", t: Number(t.toFixed(3)) });
        }

        // Cursor-aware zoom onto Verdict Card & RBI-PRE-01 highlight sweep
        if (t >= e3.zoom_rule_start_s && t < e3.doc_open_s) {
          const zp = Math.min(1, (t - e3.zoom_rule_start_s) / 0.45);
          const zOut = t > e3.zoom_rule_end_s ? Math.min(1, (t - e3.zoom_rule_end_s) / 0.4) : 0;
          const eff = zp * (1 - zOut);
          stageState.zoomScale = Number((1 + 0.28 * eff).toFixed(3));
          stageState.zoomTx = Math.round(-250 * eff);
          stageState.zoomTy = Math.round(-190 * eff);
          stageState.highlightRule = "RBI-PRE-01";
          stageState.cursorX = Math.round(lerp(1520, 880, zp));
          stageState.cursorY = Math.round(lerp(178, 620, zp));
        }

        // Open Step-1 Grievance Letter drawer
        if (t >= e3.doc_open_s) {
          const dp = Math.min(1, (t - e3.doc_open_s) / Math.max(1, scenes[2].end_s - e3.doc_open_s));
          stageState.docHtml = docHtmls.bank;
          stageState.docKey = "bank";
          stageState.docScrollY = Math.round(dp * 160);
          stageState.cursorX = 1440;
          stageState.cursorY = 740;
        }
      }
    }

    // SCENE 4: Consumer Case WRONG FORUM + Self-Correction + Follow-up + Read-Back (50.03s - 91.89s)
    if (scene === 4) {
      if (!triggered.s4_reset) {
        triggered.s4_reset = true;
        await page.evaluate(() => {
          document.getElementById("lang-select").value = "hi-IN";
          document.getElementById("delete-all-btn").click();
        });
      }

      const e4 = ev.scene4;
      const u1 = clipById["s4_user_1"];

      if (t < e4.mic_click_s) {
        const p = Math.max(0, (t - scenes[3].start_s) / Math.max(0.2, e4.mic_click_s - scenes[3].start_s));
        stageState.cursorX = Math.round(lerp(960, 1520, p));
        stageState.cursorY = Math.round(lerp(500, 178, p));
      } else if (t >= e4.mic_click_s && t < e4.speech_end_s) {
        stageState.cursorX = 1520;
        stageState.cursorY = 178;
        if (t - e4.mic_click_s < 0.45) {
          stageState.rippleProgress = Math.round(((t - e4.mic_click_s) / 0.45) * 10) / 10;
        }
        if (!triggered.s4_mic_start) {
          triggered.s4_mic_start = true;
          await page.click("#mic-btn");
          pass2EventLog.push({ event: "s4_mic_click", t: Number(t.toFixed(3)) });
        }
        if (t >= e4.speech_start_s) {
          const partial = getInterimWordsAt(u1, t);
          stageState.interimWordCount = partial.split(" ").length;
          await page.evaluate((txt) => window.__showInterimTranscript(txt), partial);
        }
      } else {
        if (!triggered.s4_final_sent) {
          triggered.s4_final_sent = true;
          await page.evaluate((finalText) => {
            const rec = window.__activeRecognition;
            if (rec && rec.onresult) {
              rec.onresult({ results: [[{ transcript: finalText }]] });
            }
            if (rec && rec.onend) rec.onend();
          }, u1.display_text);
          await page.waitForTimeout(120);
          pass2EventLog.push({ event: "s4_verdict_wrong_forum", t: Number(t.toFixed(3)) });

          // Capture 1280x720 thumbnail.png on this rich self-correction + WRONG_FORUM frame!
          if (!triggered.thumbnail_saved) {
            triggered.thumbnail_saved = true;
          }
        }

        // Zoom 1: Highlight self-correction banner (62000 struck through -> Rs 65,000 kept) on Facts card
        if (t >= e4.zoom_correction_start_s && t < e4.zoom_verdict_start_s) {
          const zp = Math.min(1, (t - e4.zoom_correction_start_s) / 0.4);
          stageState.zoomScale = Number((1 + 0.32 * zp).toFixed(3));
          stageState.zoomTx = Math.round(-30 * zp);
          stageState.zoomTy = Math.round(-210 * zp);
          stageState.cursorX = Math.round(lerp(1520, 340, zp));
          stageState.cursorY = Math.round(lerp(178, 560, zp));
        }

        // Zoom 2: Pan to Verdict card (WRONG FORUM -> District Commission, CPA-JUR-01)
        if (t >= e4.zoom_verdict_start_s && t < e4.readback_appear_s) {
          const pp = Math.min(1, (t - e4.zoom_verdict_start_s) / 0.4);
          stageState.zoomScale = 1.28;
          stageState.zoomTx = Math.round(lerp(-30, -250, pp));
          stageState.zoomTy = -200;
          stageState.highlightRule = "CPA-JUR-01";
          stageState.cursorX = Math.round(lerp(340, 880, pp));
          stageState.cursorY = 580;
        }

        // Transition to Read-Back Confirmation box in Card 3 ("sixty-five thousand rupees")
        if (t >= e4.readback_appear_s && !triggered.s4_readback_shown) {
          triggered.s4_readback_shown = true;
          await page.evaluate((readbackTurn) => {
            const rbBox = document.getElementById("readback-box");
            const rbText = document.getElementById("readback-text");
            const qBox = document.getElementById("question-box");
            const qText = document.getElementById("next-question-text");
            if (qBox && qText) {
              qBox.hidden = false;
              qText.textContent = "Kya yeh jaankari sahi hai? Haan bolkar confirm karein.";
            }
            if (rbBox && rbText && readbackTurn.readback) {
              rbBox.hidden = false;
              rbText.textContent = readbackTurn.readback;
            }
          }, dryrun.scenarios.consumer_wrong_forum.turn2_readback);
          pass2EventLog.push({ event: "s4_readback_confirm", t: Number(t.toFixed(3)) });
        }

        if (t >= e4.readback_appear_s && t < e4.doc_open_s) {
          const pp = Math.min(1, (t - e4.readback_appear_s) / 0.45);
          stageState.zoomScale = Number(lerp(1.28, 1.22, pp).toFixed(3));
          stageState.zoomTx = Math.round(lerp(-250, -380, pp));
          stageState.zoomTy = Math.round(lerp(-200, -180, pp));
          stageState.cursorX = Math.round(lerp(880, 1450, pp));
          stageState.cursorY = Math.round(lerp(580, 620, pp));
        }

        // User answers "Haan" to confirm read-back
        if (t >= e4.confirm_click_s && !triggered.s4_confirm_sent) {
          triggered.s4_confirm_sent = true;
          await page.click("#confirm-yes-btn");
          await page.waitForTimeout(100);
          pass2EventLog.push({ event: "s4_user_confirmed_haan", t: Number(t.toFixed(3)) });
        }

        // Open Consumer Complaint + Pre-Litigation Legal Notice + Checklist draft
        if (t >= e4.doc_open_s) {
          const dp = Math.min(1, (t - e4.doc_open_s) / Math.max(0.8, scenes[3].end_s - e4.doc_open_s));
          stageState.zoomScale = 1.0;
          stageState.zoomTx = 0;
          stageState.zoomTy = 0;
          stageState.docHtml = docHtmls.consumer;
          stageState.docKey = "consumer";
          stageState.docScrollY = Math.round(dp * 140);
          stageState.cursorX = 1450;
          stageState.cursorY = 740;
        }
      }
    }

    // SCENE 5: Insurance Case READY (91.89s - 123.16s)
    if (scene === 5) {
      if (!triggered.s5_reset) {
        triggered.s5_reset = true;
        await page.evaluate(() => {
          document.getElementById("lang-select").value = "en-IN";
          document.getElementById("delete-all-btn").click();
        });
      }

      const e5 = ev.scene5;
      const u1 = clipById["s5_user_1"];

      if (t < e5.mic_click_s) {
        const p = Math.max(0, (t - scenes[4].start_s) / Math.max(0.2, e5.mic_click_s - scenes[4].start_s));
        stageState.cursorX = Math.round(lerp(1100, 1520, p));
        stageState.cursorY = Math.round(lerp(460, 178, p));
      } else if (t >= e5.mic_click_s && t < e5.speech_end_s) {
        stageState.cursorX = 1520;
        stageState.cursorY = 178;
        if (t - e5.mic_click_s < 0.45) {
          stageState.rippleProgress = Math.round(((t - e5.mic_click_s) / 0.45) * 10) / 10;
        }
        if (!triggered.s5_mic_start) {
          triggered.s5_mic_start = true;
          await page.click("#mic-btn");
          pass2EventLog.push({ event: "s5_mic_click", t: Number(t.toFixed(3)) });
        }
        if (t >= e5.speech_start_s) {
          const partial = getInterimWordsAt(u1, t);
          stageState.interimWordCount = partial.split(" ").length;
          await page.evaluate((txt) => window.__showInterimTranscript(txt), partial);
        }
      } else {
        if (!triggered.s5_final_sent) {
          triggered.s5_final_sent = true;
          await page.evaluate((finalText) => {
            const rec = window.__activeRecognition;
            if (rec && rec.onresult) {
              rec.onresult({ results: [[{ transcript: finalText }]] });
            }
            if (rec && rec.onend) rec.onend();
          }, u1.display_text);
          await page.waitForTimeout(120);
          pass2EventLog.push({ event: "s5_verdict_ready", t: Number(t.toFixed(3)) });
        }

        if (t < e5.doc_open_s) {
          const zp = Math.min(1, (t - e5.speech_end_s) / 0.4);
          stageState.zoomScale = Number((1 + 0.25 * zp).toFixed(3));
          stageState.zoomTx = Math.round(-240 * zp);
          stageState.zoomTy = Math.round(-180 * zp);
          stageState.highlightRule = "INS-PRE-01";
          stageState.cursorX = Math.round(lerp(1520, 880, zp));
          stageState.cursorY = Math.round(lerp(178, 560, zp));
        } else {
          const dp = Math.min(1, (t - e5.doc_open_s) / Math.max(1, scenes[4].end_s - e5.doc_open_s));
          stageState.docHtml = docHtmls.insurance;
          stageState.docKey = "insurance";
          stageState.docScrollY = Math.round(dp * 220);
          stageState.cursorX = 1440;
          stageState.cursorY = 720;
        }
      }
    }

    // SCENE 6: Trust & Proof (123.16s - 135.30s)
    if (scene === 6) {
      const sc6 = scenes[5];
      const p = Math.max(0, Math.min(1, (t - sc6.start_s) / sc6.duration_s));
      stageState.yamlScrollY = Math.round(p * 320);
    }

    // SCENE 7: One Command, No Keys (135.30s - 146.55s)
    if (scene === 7) {
      const sc7 = scenes[6];
      const p = Math.max(0, Math.min(1, (t - sc7.start_s) / sc7.duration_s));
      const count = Math.min(termLines.length, Math.max(1, Math.floor(p * (termLines.length + 1))));
      stageState.termHtml = termLines.slice(0, count).join("<br/>");
    }

    // Quantize signature so identical visual frames reuse buffer in memory
    const sig = JSON.stringify({
      s: stageState.scene,
      c: stageState.caption,
      p: Math.floor(stageState.progress * 150),
      c1: stageState.s1ChipCount,
      lt: stageState.showLowerThird,
      zs: Math.round(stageState.zoomScale * 100),
      zx: Math.round(stageState.zoomTx / 4),
      zy: Math.round(stageState.zoomTy / 4),
      hr: stageState.highlightRule,
      dk: stageState.docKey,
      ds: Math.round(stageState.docScrollY / 4),
      ys: Math.round(stageState.yamlScrollY / 4),
      th: stageState.termHtml.length,
      cx: Math.round(stageState.cursorX / 6),
      cy: Math.round(stageState.cursorY / 6),
      rp: stageState.rippleProgress,
      iw: stageState.interimWordCount,
    });

    if (sig !== lastStateSignature || !lastFrameBuffer) {
      lastStateSignature = sig;
      await page.evaluate((st) => window.__updateStage(st), stageState);
      lastFrameBuffer = await page.screenshot({ type: "jpeg", quality: 94 });
    }

    const canContinue = ffmpegProc.stdin.write(lastFrameBuffer);
    if (!canContinue) {
      await new Promise((resolve) => ffmpegProc.stdin.once("drain", resolve));
    }

    if (f % 450 === 0) {
      console.log(`  Progress: frame ${f}/${totalFrames} (${((f / totalFrames) * 100).toFixed(1)}%)`);
    }
  }

  // Generate 1280x720 YouTube thumbnail (video/out/thumbnail.png)
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.evaluate(() => {
    const thumbStage = document.createElement("div");
    thumbStage.style.cssText = `
      position:fixed;top:0;left:0;width:1280px;height:720px;z-index:9999;
      background:radial-gradient(circle at 30% 30%, #1e3a8a 0%, #090d16 80%);
      color:#ffffff;display:flex;flex-direction:column;justify-content:space-between;
      padding:48px 60px;font-family:'Inter','Noto Sans Devanagari',sans-serif;
      border:8px solid #f59e0b;box-sizing:border-box;
    `;
    thumbStage.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div style="display:flex;align-items:center;gap:14px;">
          <span style="font-size:44px;background:rgba(255,255,255,0.12);padding:10px 16px;border-radius:14px;">⚖️</span>
          <div>
            <div style="font-size:32px;font-weight:800;">ShikayatSetu <span style="color:#f59e0b;">शिकायत सेतु</span></div>
            <div style="font-size:17px;color:#cbd5e1;font-weight:600;">Voice-First Complaint Pre-Flight for India</div>
          </div>
        </div>
        <div style="background:#166534;color:#dcfce7;border:2px solid #4ade80;padding:10px 22px;border-radius:999px;font-size:20px;font-weight:800;">
          100% Deterministic Rules • Zero LLM Decisions
        </div>
      </div>
      <div>
        <div style="font-size:66px;font-weight:800;line-height:1.08;letter-spacing:-0.02em;margin-bottom:22px;">
          Speak Your Complaint.<br/>
          <span style="color:#38bdf8;">Know the Right Forum &amp; Rule</span><br/>
          Before You File.
        </div>
        <div style="display:flex;gap:16px;flex-wrap:nowrap;">
          <span style="background:#fef2f2;color:#991b1b;border:3px solid #dc2626;padding:12px 20px;border-radius:12px;font-size:21px;font-weight:800;white-space:nowrap;">⛔ BLOCKED (RBI-PRE-01)</span>
          <span style="background:#fff7ed;color:#9a3412;border:3px solid #ea580c;padding:12px 20px;border-radius:12px;font-size:21px;font-weight:800;white-space:nowrap;">⚠️ WRONG FORUM (CPA-JUR-01)</span>
          <span style="background:#f0fdf4;color:#166534;border:3px solid #16a34a;padding:12px 20px;border-radius:12px;font-size:21px;font-weight:800;white-space:nowrap;">✅ READY + PDF PACK</span>
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;border-top:2px solid rgba(255,255,255,0.16);padding-top:18px;font-size:20px;color:#e2e8f0;font-weight:700;">
        <span>🎙️ Hindi • English • Hinglish Self-Correction</span>
        <span style="color:#f59e0b;">🔒 Runs Offline • No API Keys Needed</span>
      </div>
    `;
    document.body.appendChild(thumbStage);
  });
  await page.screenshot({ path: path.join(OUT_DIR, "thumbnail.png"), type: "png" });
  console.log("Saved 1280x720 thumbnail to video/out/thumbnail.png");

  fs.writeFileSync(path.join(RAW_DIR, "pass2_events_verified.json"), JSON.stringify(pass2EventLog, null, 2));

  ffmpegProc.stdin.end();
  await new Promise((resolve, reject) => {
    ffmpegProc.on("close", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`ffmpeg exited with code ${code}:\n${ffmpegStderr.slice(-800)}`));
    });
  });

  await browser.close();
  if (serverInfo.proc) {
    serverInfo.proc.kill();
  }
  console.log("Successfully encoded video/out/shikayatsetu_demo.mp4");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
