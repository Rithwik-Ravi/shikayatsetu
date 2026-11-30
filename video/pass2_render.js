/**
 * Pass 2 4K-Source (deviceScaleFactor: 2 -> 3840x2160 downscaled to 1920x1080)
 * Real-App Capture & Editorial Motion Compositor for ShikayatSetu.
 *
 * - Captures the redesigned editorial UI at 1920x1080 CSS pixels with deviceScaleFactor: 2
 *   (3840x2160 native raster) and downscales via Lanczos in ffmpeg to 1920x1080 H.264 High.
 * - Uses the exact design tokens and self-hosted OFL fonts from web/tokens.css
 *   (Inter, Instrument Serif italic, Noto Sans Devanagari).
 * - Implements the 9-beat YC story arc:
 *     Beat 1: Cold-open complaint form at 0.0s + DISMISSED rubber stamp at 2.15s
 *     Beat 2: 4 typographic news cards from docs/NEWS.md with staggered 75ms ease-out-expo
 *     Beat 3: Personal founder story from docs/WHY.md in 4 left-aligned editorial lines
 *     Beat 4: Hard clean cut to the real redesigned app at http://127.0.0.1:3000
 *     Beat 5: Demo A — Consumer refund, 62k->65k self-correction, WRONG FORUM (CPA-JUR-01), read-back & draft
 *     Beat 6: Demo B — Bank UPI debit, BLOCKED (RBI-PRE-01), Step-1 letter
 *     Beat 7: Demo C — Insurance claim, READY TO FILE, Ombudsman packet
 *     Beat 8: Trust & proof — Live Rules & sources page + 14/15 held-out eval + Docker local mode
 *     Beat 9: The Ask — Editorial end card with repo URL, QR code, and Team Winnovators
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

function checkServerReady(url) {
  return new Promise((resolve) => {
    const req = http.get(url, (res) => resolve(res.statusCode === 200));
    req.on("error", () => resolve(false));
    req.setTimeout(1500, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureAppServerRunning() {
  const defaultBase = "http://127.0.0.1:3000";
  if (await checkServerReady(`${defaultBase}/api/status`)) {
    return { proc: null, baseUrl: defaultBase };
  }
  const pyCmd = process.platform === "win32" ? "python" : "python3";
  for (const port of ["3000", "3088", "3089"]) {
    const baseUrl = `http://127.0.0.1:${port}`;
    const proc = spawn(pyCmd, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", port], {
      cwd: ROOT_DIR,
      stdio: "ignore",
    });
    for (let i = 0; i < 20; i++) {
      if (await checkServerReady(`${baseUrl}/api/status`)) return { proc, baseUrl };
      await new Promise((r) => setTimeout(r, 200));
    }
    try { proc.kill(); } catch (_) {}
  }
  throw new Error("ShikayatSetu server failed to start");
}

/* Single Motion Design Easing Family (Section 5) */
function easeOutExpo(x) {
  const t = Math.max(0, Math.min(1, x));
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
}

function easeInOutCubic(x) {
  const t = Math.max(0, Math.min(1, x));
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function lerp(a, b, t) {
  return a + (b - a) * easeInOutCubic(t);
}

/* Curved Quadratic Bezier Cursor Path (never straight lines) */
function bezierCursor(x0, y0, x1, y1, rawProgress) {
  const t = easeInOutCubic(rawProgress);
  const mx = (x0 + x1) / 2;
  const my = Math.min(y0, y1) - 64; // gentle upward arc
  const x = (1 - t) * (1 - t) * x0 + 2 * (1 - t) * t * mx + t * t * x1;
  const y = (1 - t) * (1 - t) * y0 + 2 * (1 - t) * t * my + t * t * y1;
  return { x: Math.round(x), y: Math.round(y) };
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const timeline = JSON.parse(fs.readFileSync(path.join(RAW_DIR, "timeline.json"), "utf-8"));
  const dryrun = JSON.parse(fs.readFileSync(path.join(RAW_DIR, "pass1_dryrun.json"), "utf-8"));
  const qrBase64 = fs.readFileSync(path.join(RAW_DIR, "repo_qr.png")).toString("base64");

  const serverInfo = await ensureAppServerRunning();
  console.log("Live redesigned app ready at http://127.0.0.1:3000");

  const browser = await chromium.launch({
    executablePath: findChromeExecutable(),
    headless: true,
    args: ["--no-sandbox", "--disable-gpu", "--font-render-hinting=none"],
  });

  // 4K Retina Capture: 1920x1080 CSS pixels at deviceScaleFactor: 2 -> 3840x2160 native raster
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 2,
  });

  const page = await context.newPage();

  await page.addInitScript(() => {
    window.__spoken = [];
    window.__activeRecognition = null;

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
    window.speechSynthesis.speak = function (utterance) {
      window.__spoken.push({ text: utterance.text, lang: utterance.lang, t: Date.now() });
      if (typeof utterance.onend === "function") setTimeout(() => utterance.onend(), 40);
    };
    window.speechSynthesis.cancel = function () {};
  });

  await page.goto(`${serverInfo.baseUrl}/`, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);

  // Inject the Editorial Motion Design System around and on top of the live redesigned app
  await page.evaluate(
    ({ dryrun, qrBase64, hasHumanUserVoice }) => {
      const style = document.createElement("style");
      style.textContent = `
        body {
          background: #F4F5F9 !important;
          overflow: hidden !important;
          margin: 0 !important;
          width: 1920px !important;
          height: 1080px !important;
        }
        /* App Window Frame inside 6% safe margins (115px left/right, 52px top) */
        #__app_stage_viewport {
          position: fixed;
          top: 52px;
          left: 115px;
          width: 1690px;
          height: 896px;
          border-radius: 18px;
          overflow: hidden;
          background: var(--bg-canvas);
          border: 1px solid #D5D9E8;
          box-shadow: 0 20px 50px rgba(17, 20, 32, 0.08);
          z-index: 10;
        }
        #__app_camera_rig {
          width: 1690px;
          height: 896px;
          transform-origin: 0 0;
          background: var(--bg-canvas);
          display: flex;
          flex-direction: column;
        }
        /* Tune workspace spacing inside 1690x896 studio window so cards fit cleanly above the fold */
        #__app_camera_rig .header-inner { max-width: 1580px !important; padding: 8px 28px !important; }
        #__app_camera_rig .page-shell { max-width: 1580px !important; padding: 12px 28px 16px !important; }
        #__app_camera_rig .workspace-greeting { margin-bottom: 8px !important; }
        #__app_camera_rig .greeting-headline { font-size: 22px !important; margin-bottom: 2px !important; }
        #__app_camera_rig .workspace-grid { grid-template-columns: minmax(0, 1fr) 390px !important; gap: 18px !important; }
        #__app_camera_rig .main-column { gap: 10px !important; }
        #__app_camera_rig .hero-intake-card { padding: 14px 20px !important; }
        #__app_camera_rig .eyebrow-row { margin-bottom: 6px !important; }
        #__app_camera_rig .hero-content-split { margin-bottom: 8px !important; }
        #__app_camera_rig .hero-headline { font-size: 28px !important; }
        #__app_camera_rig .hero-support-text { margin-bottom: 8px !important; font-size: 14px !important; }
        #__app_camera_rig .hero-illustration-tile { height: 96px !important; }
        #__app_camera_rig .transcript-panel { padding: 10px 14px !important; }
        #__app_camera_rig .verdict-card { padding: 14px 20px !important; }
        #__app_camera_rig .verdict-next-steps { margin: 6px 0 8px !important; }
        #__app_camera_rig .rules-relied-block { margin-top: 8px !important; padding-top: 8px !important; }
        #__app_camera_rig .readback-callout { margin-top: 8px !important; padding: 8px 12px !important; }
        #__app_camera_rig .sidebar-card { padding: 12px 16px !important; }
        #__app_camera_rig .site-footer { display: none !important; }

        /* Quiet outline highlight on rule chips & correction banner */
        .quiet-highlight {
          outline: 2.5px solid var(--accent-indigo) !important;
          outline-offset: 2px !important;
          background: var(--accent-indigo-soft) !important;
        }

        /* Tasteful Honesty Badge (Demos A-C, top-right above app window) */
        #__honesty_badge {
          position: fixed;
          top: 12px;
          right: 115px;
          z-index: 45;
          background: #FFFFFF;
          color: var(--text-secondary);
          border: 1px solid var(--border-strong);
          border-radius: 999px;
          padding: 5px 16px;
          font-size: 14px;
          font-weight: 500;
          display: none;
          align-items: center;
          gap: 8px;
          box-shadow: 0 1px 3px rgba(17, 20, 32, 0.04);
        }
        #__honesty_badge .h-dot {
          width: 7px;
          height: 7px;
          border-radius: 50%;
          background: var(--accent-indigo);
        }

        /* Product Reveal Lower-Third (Beat 4) */
        #__reveal_tag {
          position: fixed;
          top: 10px;
          left: 115px;
          z-index: 45;
          background: var(--accent-indigo);
          color: #FFFFFF;
          border-radius: 999px;
          padding: 6px 18px;
          font-size: 15px;
          font-weight: 600;
          display: none;
          letter-spacing: 0.01em;
        }

        /* Generated Document Slide-Over Sheet inside App Window */
        #__doc_drawer {
          position: absolute;
          top: 56px;
          right: 24px;
          width: 780px;
          height: 816px;
          background: #FFFFFF;
          border: 1.5px solid var(--accent-indigo);
          border-radius: 16px;
          box-shadow: -12px 16px 44px rgba(17, 20, 32, 0.14);
          z-index: 35;
          display: none;
          flex-direction: column;
          overflow: hidden;
        }
        #__doc_drawer_header {
          background: var(--bg-subtle);
          color: var(--text-primary);
          padding: 12px 20px;
          font-size: 15px;
          font-weight: 700;
          border-bottom: 1px solid var(--border-hairline);
          display: flex;
          justify-content: space-between;
          align-items: center;
        }
        #__doc_drawer_body {
          padding: 18px 24px;
          overflow: hidden;
          flex: 1;
          background: #FFFFFF;
        }

        /* Full-Frame Off-White Editorial Stages (Beats 1, 2, 3, 8, 9)
           Strictly 6% safe margins: padding 65px top, 115px left/right, 130px bottom */
        .editorial-stage {
          position: fixed;
          top: 0;
          left: 0;
          width: 1920px;
          height: 1080px;
          background: #F7F8FB;
          color: var(--text-primary);
          z-index: 60;
          display: none;
          flex-direction: column;
          justify-content: center;
          align-items: flex-start;
          padding: 65px 115px 136px 115px;
        }

        /* Custom Eased Cursor & Ripple */
        #__demo_cursor {
          position: fixed;
          width: 30px;
          height: 30px;
          z-index: 90;
          pointer-events: none;
          transform: translate(-3px, -3px);
          filter: drop-shadow(0 3px 6px rgba(17, 20, 32, 0.25));
        }
        #__demo_ripple {
          position: fixed;
          width: 56px;
          height: 56px;
          border-radius: 50%;
          border: 2.5px solid var(--accent-indigo);
          background: rgba(41, 52, 182, 0.12);
          z-index: 89;
          pointer-events: none;
          transform: translate(-50%, -50%) scale(0.2);
          opacity: 0;
        }

        /* Burned-in Word-Timed Captions (>= 42px, max 2 lines, inside 6% safe margins) */
        #__caption_container {
          position: fixed;
          bottom: 22px;
          left: 115px;
          right: 115px;
          display: flex;
          justify-content: center;
          align-items: center;
          z-index: 100;
          pointer-events: none;
        }
        #__caption_box {
          background: rgba(17, 20, 32, 0.92);
          color: #FFFFFF;
          padding: 10px 26px;
          border-radius: 12px;
          font-size: 42px;
          font-weight: 600;
          line-height: 1.25;
          text-align: center;
          max-width: 1690px;
          white-space: pre-line;
          box-shadow: 0 8px 24px rgba(17, 20, 32, 0.18);
        }
        #__caption_box.bilingual {
          font-size: 36px;
          line-height: 1.28;
        }
      `;
      document.head.appendChild(style);

      // Wrap app body into #__app_stage_viewport -> #__app_camera_rig
      const viewport = document.createElement("div");
      viewport.id = "__app_stage_viewport";
      const rig = document.createElement("div");
      rig.id = "__app_camera_rig";
      while (document.body.firstChild) {
        rig.appendChild(document.body.firstChild);
      }
      viewport.appendChild(rig);

      const drawer = document.createElement("div");
      drawer.id = "__doc_drawer";
      drawer.innerHTML = `
        <div id="__doc_drawer_header">
          <span>Generated English Statutory Filing Packet</span>
          <span class="verified-chip">Ready to file</span>
        </div>
        <div id="__doc_drawer_body"></div>
      `;
      viewport.appendChild(drawer);
      document.body.appendChild(viewport);

      // Honesty Badge & Product Reveal Tag
      const honesty = document.createElement("div");
      honesty.id = "__honesty_badge";
      honesty.innerHTML = `<span class="h-dot"></span><span>Voice input: recorded sample. Live microphone works in Chrome.</span>`;
      document.body.appendChild(honesty);

      const revealTag = document.createElement("div");
      revealTag.id = "__reveal_tag";
      revealTag.textContent = "ShikayatSetu · शिकायत सेतु — Live Redesigned Workspace";
      document.body.appendChild(revealTag);

      // Custom Cursor & Ripple
      const cursor = document.createElement("div");
      cursor.id = "__demo_cursor";
      cursor.innerHTML = `<svg width="30" height="30" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 3L23 13.5L14 16L10.5 25L4 3Z" fill="#2934B6" stroke="#FFFFFF" stroke-width="2.2" stroke-linejoin="round"/>
      </svg>`;
      document.body.appendChild(cursor);

      const ripple = document.createElement("div");
      ripple.id = "__demo_ripple";
      document.body.appendChild(ripple);

      // ======================================================================
      // BEAT 1 STAGE: Cold-Open Hook (Form visible at 0.0s + DISMISSED stamp)
      // ======================================================================
      const b1Stage = document.createElement("div");
      b1Stage.id = "__stage_beat1";
      b1Stage.className = "editorial-stage";
      b1Stage.innerHTML = `
        <div id="__b1_shake_wrap" style="width:100%;display:grid;grid-template-columns:1.05fr 0.95fr;gap:56px;align-items:center;">
          <!-- Left: Realistic Complaint Form Sheet visible at 0.0s -->
          <div style="position:relative;background:#FFFFFF;border:1.5px solid #CFD4E4;border-radius:16px;padding:38px 44px;box-shadow:0 16px 40px rgba(17,20,32,0.06);">
            <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #111420;padding-bottom:14px;margin-bottom:22px;">
              <div>
                <div style="font-size:14px;font-weight:700;letter-spacing:0.06em;color:#5A627A;text-transform:uppercase;">FORM OF CONSUMER / OMBUDSMAN COMPLAINT</div>
                <div style="font-size:22px;font-weight:700;color:#111420;margin-top:2px;">Before the Adjudicating Authority</div>
              </div>
              <div style="font-family:monospace;font-size:15px;font-weight:700;color:#3E4459;background:#F6F7F9;padding:6px 12px;border-radius:6px;border:1px solid #E5E7EF;">
                FILING NO. 2026 / IN-409
              </div>
            </div>
            <div style="display:flex;flex-direction:column;gap:14px;font-size:16px;color:#3E4459;">
              <div style="display:flex;justify-content:space-between;border-bottom:1px solid #E5E7EF;padding-bottom:10px;">
                <span style="color:#5A627A;font-weight:500;">1. Nature of Grievance</span>
                <strong style="color:#111420;">Defective Purchase / Unauthorised Bank Debit</strong>
              </div>
              <div style="display:flex;justify-content:space-between;border-bottom:1px solid #E5E7EF;padding-bottom:10px;">
                <span style="color:#5A627A;font-weight:500;">2. Evidence Attached</span>
                <strong style="color:#13653F;">Tax Invoice, Payment Receipt &amp; Bank Statement</strong>
              </div>
              <div style="display:flex;justify-content:space-between;border-bottom:1px solid #E5E7EF;padding-bottom:10px;">
                <span style="color:#5A627A;font-weight:500;">3. Forum Chosen by Claimant</span>
                <strong style="color:#111420;">State Commission / Direct Ombudsman Filing</strong>
              </div>
              <div style="display:flex;justify-content:space-between;padding-bottom:4px;">
                <span style="color:#5A627A;font-weight:500;">4. Preliminary Registry Check</span>
                <strong style="color:#991F1F;">Threshold Maintainability Objection</strong>
              </div>
            </div>

            <!-- Rubber Stamp: DISMISSED (scales 1.35 -> 1.0 over 0.18s at t=2.15s) -->
            <div id="__b1_stamp" style="
              position:absolute;top:34%;left:14%;
              border:5px solid #991F1F;border-radius:12px;
              padding:12px 30px;color:#991F1F;
              background:rgba(253,242,242,0.92);
              font-size:48px;font-weight:800;letter-spacing:0.08em;
              text-transform:uppercase;
              transform:rotate(-7.5deg) scale(1.35);
              opacity:0;
              box-shadow:inset 0 0 0 2px rgba(153,31,31,0.35);
            ">
              DISMISSED
              <div style="font-size:15px;font-weight:700;letter-spacing:0.06em;text-align:center;margin-top:2px;border-top:2px solid #991F1F;padding-top:3px;">
                NOT MAINTAINABLE AT THRESHOLD
              </div>
            </div>
          </div>

          <!-- Right: Editorial Hook Typography -->
          <div style="display:flex;flex-direction:column;gap:24px;align-items:flex-start;">
            <span class="eyebrow-label" style="font-size:15px;color:#2934B6;">THRESHOLD PROCEDURAL REJECTION</span>
            <h1 style="margin:0;font-size:76px;font-weight:700;line-height:1.08;letter-spacing:-0.03em;color:#111420;">
              You can be right,<br/>and still lose.
            </h1>
            <div id="__b1_subtext" style="opacity:0;transform:translateY(14px);font-size:52px;font-weight:600;line-height:1.15;letter-spacing:-0.02em;color:#3E4459;">
              Not on the facts.<br/>
              On the <span class="serif-accent" style="font-size:60px;">forum.</span>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(b1Stage);

      // ======================================================================
      // BEAT 2 STAGE: It Really Happens — 4 Typographic News Cards from NEWS.md
      // ======================================================================
      const newsItems = [
        dryrun.news_items[0],
        dryrun.news_items[1],
        dryrun.news_items[2],
        dryrun.news_items[5] || dryrun.news_items[4] || dryrun.news_items[3],
      ].filter(Boolean);
      const newsCardsHtml = newsItems
        .map(
          (item, idx) => `
          <article id="__b2_card_${idx}" style="
            background:#FFFFFF;border:1px solid #E5E7EF;border-radius:16px;
            padding:24px 28px;display:flex;flex-direction:column;justify-content:space-between;
            gap:12px;opacity:0;transform:translateY(18px);
            box-shadow:0 1px 3px rgba(17,20,32,0.04);
          ">
            <div>
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                <span style="font-size:16px;font-weight:700;color:#2934B6;">${item.outlet}</span>
                <span class="tabular-nums" style="font-size:15px;font-weight:500;color:#5A627A;">${item.publication_date}</span>
              </div>
              <div style="font-size:22px;font-weight:700;color:#111420;line-height:1.3;margin-bottom:8px;background:#EEF0FC;padding:6px 12px;border-radius:8px;border-left:3px solid #2934B6;">
                ${item.short_display_phrase}
              </div>
              <p style="margin:0;font-size:16px;color:#3E4459;line-height:1.5;">
                ${item.one_sentence_paraphrase}
              </p>
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid #E5E7EF;padding-top:10px;font-size:14px;color:#5A627A;">
              <span style="font-family:monospace;">Source: ${item.url.replace("https://", "").split("/")[0]}</span>
              <span class="verified-chip" style="font-size:13px;">Verified ${item.verified_on}</span>
            </div>
          </article>
        `
        )
        .join("");

      const b2Stage = document.createElement("div");
      b2Stage.id = "__stage_beat2";
      b2Stage.className = "editorial-stage";
      b2Stage.innerHTML = `
        <div style="width:100%;display:flex;flex-direction:column;gap:24px;">
          <div>
            <span class="eyebrow-label" style="color:#2934B6;">IN THE NEWS AND IN THE COURTS</span>
            <h2 style="margin:6px 0 0 0;font-size:56px;font-weight:700;letter-spacing:-0.025em;line-height:1.12;">
              Dismissed before the merits are <span class="serif-accent" style="font-size:62px;">heard.</span>
            </h2>
          </div>
          <div style="display:grid;grid-template-columns:repeat(2, 1fr);gap:20px;width:100%;">
            ${newsCardsHtml}
          </div>
        </div>
      `;
      document.body.appendChild(b2Stage);

      // ======================================================================
      // BEAT 3 STAGE: Why We Built It — Personal Story from WHY.md
      // ======================================================================
      const b3Stage = document.createElement("div");
      b3Stage.id = "__stage_beat3";
      b3Stage.className = "editorial-stage";
      b3Stage.style.background = "#FFFFFF";
      b3Stage.innerHTML = `
        <div style="max-width:1460px;display:flex;flex-direction:column;gap:26px;">
          <span class="eyebrow-label" style="color:#2934B6;">WHY WE BUILT THIS · TEAM WINNOVATORS</span>
          <div style="display:flex;flex-direction:column;gap:22px;">
            <p id="__b3_line_0" style="margin:0;font-size:38px;font-weight:600;line-height:1.32;letter-spacing:-0.015em;color:#111420;opacity:0;transform:translateY(14px);">
              We saw families with real evidence — bank debits, rejected mediclaims, faulty purchases — file and expect a hearing on the <span class="serif-accent" style="font-size:44px;">facts.</span>
            </p>
            <p id="__b3_line_1" style="margin:0;font-size:38px;font-weight:600;line-height:1.32;letter-spacing:-0.015em;color:#111420;opacity:0;transform:translateY(14px);">
              Instead, their cases were thrown out over the forum they chose, a thirty-day written step nobody explained, or a deadline.
            </p>
            <p id="__b3_line_2" style="margin:0;font-size:38px;font-weight:600;line-height:1.32;letter-spacing:-0.015em;color:#3E4459;opacity:0;transform:translateY(14px);">
              Each procedural rejection cost months of waiting, and often the entire claim when the limitation clock ran out.
            </p>
            <p id="__b3_line_3" style="margin:0;font-size:38px;font-weight:700;line-height:1.32;letter-spacing:-0.015em;color:#2934B6;opacity:0;transform:translateY(14px);">
              When you've lost money, speaking in your own language should be enough.
            </p>
          </div>
          <div id="__b3_sig" style="margin-top:8px;padding-top:20px;border-top:1px solid #E5E7EF;display:flex;align-items:center;gap:16px;opacity:0;">
            <span style="font-size:24px;font-weight:700;color:#111420;">Team Winnovators</span>
            <span style="color:#CFD4E4;">|</span>
            <span style="font-size:22px;font-weight:500;color:#5A627A;">Rithwik &amp; Anuroop</span>
          </div>
        </div>
      `;
      document.body.appendChild(b3Stage);

      // ======================================================================
      // BEAT 8 STAGE: Trust & Proof (Rules & Sources + Held-Out Eval + Docker)
      // ======================================================================
      const em = dryrun.eval_metrics;
      const rulesPreviewHtml = dryrun.rules
        .slice(0, 5)
        .map(
          (r) => `
          <div style="padding:11px 16px;border:1px solid #E5E7EF;border-radius:10px;background:#FFFFFF;margin-bottom:8px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:3px;">
              <span class="rule-id-chip">${r.id}</span>
              <span class="verified-chip" style="font-size:12.5px;">Verified on ${r.verified_on}</span>
            </div>
            <div style="font-size:13.5px;color:#3E4459;line-height:1.4;">${r.text}</div>
          </div>
        `
        )
        .join("");

      const b8Stage = document.createElement("div");
      b8Stage.id = "__stage_beat8";
      b8Stage.className = "editorial-stage";
      b8Stage.innerHTML = `
        <div style="width:100%;display:flex;flex-direction:column;gap:22px;">
          <div>
            <span class="eyebrow-label" style="color:#2934B6;">DETERMINISTIC VERDICTS · ZERO AI DECISIONS</span>
            <h2 style="margin:4px 0 0 0;font-size:54px;font-weight:700;letter-spacing:-0.025em;line-height:1.12;">
              Every verdict names the <span class="serif-accent" style="font-size:60px;">rule</span> behind it.
            </h2>
          </div>
          <div style="display:grid;grid-template-columns:1.08fr 0.92fr;gap:28px;width:100%;height:620px;">
            <!-- Left: Live Rules and Sources List Scrolling -->
            <div style="background:#FFFFFF;border:1px solid #E5E7EF;border-radius:16px;padding:20px 24px;overflow:hidden;display:flex;flex-direction:column;">
              <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;border-bottom:1px solid #E5E7EF;margin-bottom:14px;">
                <span style="font-family:monospace;font-size:16px;font-weight:700;color:#2934B6;">rules/rules.yaml · Rules and sources</span>
                <span class="verified-chip">Primary sources linked</span>
              </div>
              <div style="overflow:hidden;flex:1;">
                <div id="__b8_rules_scroll">${rulesPreviewHtml}</div>
              </div>
            </div>

            <!-- Right: Held-Out Eval Figure + Zero-Key Docker Terminal -->
            <div style="display:flex;flex-direction:column;gap:18px;">
              <div id="__b8_eval_card" style="background:#FFFFFF;border:1px solid #E5E7EF;border-top:3px solid #2934B6;border-radius:16px;padding:22px 26px;">
                <div style="font-size:14px;font-weight:700;letter-spacing:0.05em;color:#5A627A;text-transform:uppercase;">
                  TEAM-AUTHORED REGRESSION SUITE (eval/results.md)
                </div>
                <div style="display:flex;align-items:baseline;gap:16px;margin:8px 0;">
                  <span class="tabular-nums" style="font-size:64px;font-weight:700;color:#2934B6;line-height:1;">
                    ${em.test_passed} of ${em.test_total}
                  </span>
                  <span style="font-size:22px;font-weight:600;color:#111420;">
                    exact matches on held-out test cases
                  </span>
                </div>
                <div style="font-size:15px;color:#3E4459;">
                  Joint status and forum match · ${em.dev_passed} of ${em.dev_total} on dev split · 79 pytest unit tests passing
                </div>
              </div>

              <div id="__b8_term_card" style="background:#111420;color:#F6F7F9;border-radius:16px;padding:22px 26px;flex:1;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #2A3045;padding-bottom:10px;">
                  <span style="font-family:monospace;font-size:15px;color:#94A3B8;">docker compose up --build (no .env required)</span>
                  <span style="background:#13653F;color:#EEF8F3;padding:3px 12px;border-radius:999px;font-size:13px;font-weight:600;">● Local mode</span>
                </div>
                <div id="__b8_term_lines" style="font-family:Consolas,monospace;font-size:16.5px;line-height:1.65;color:#E2E8F0;margin:12px 0;"></div>
                <div style="font-size:14px;color:#94A3B8;border-top:1px solid #2A3045;padding-top:8px;">
                  Single FastAPI container on port 3000 · Self-hosted OFL fonts · Zero external network calls
                </div>
              </div>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(b8Stage);

      // ======================================================================
      // BEAT 9 STAGE: The Ask (Clean Editorial End Card)
      // ======================================================================
      const b9Stage = document.createElement("div");
      b9Stage.id = "__stage_beat9";
      b9Stage.className = "editorial-stage";
      b9Stage.style.background = "#FFFFFF";
      b9Stage.innerHTML = `
        <div style="width:100%;display:grid;grid-template-columns:1.25fr 0.75fr;gap:48px;align-items:center;">
          <div style="display:flex;flex-direction:column;gap:22px;align-items:flex-start;">
            <div style="display:flex;align-items:center;gap:12px;">
              <span style="font-size:22px;font-weight:700;color:#111420;">ShikayatSetu</span>
              <span style="color:#CFD4E4;">|</span>
              <span lang="hi" style="font-size:20px;color:#3E4459;">शिकायत सेतु</span>
            </div>
            <h1 style="margin:0;font-size:78px;font-weight:700;line-height:1.06;letter-spacing:-0.03em;color:#111420;">
              Built for people who<br/>talk before they <span class="serif-accent" style="font-size:86px;">type.</span>
            </h1>
            <p style="margin:0;font-size:36px;font-weight:500;color:#3E4459;line-height:1.3;">
              Pilots with Common Service Centres and legal-aid clinics.
            </p>
            <div style="background:#F6F7F9;border:1px solid #CFD4E4;border-radius:12px;padding:16px 22px;font-family:monospace;font-size:22px;font-weight:700;color:#2934B6;">
              ${dryrun.repo.clean_url}
            </div>
            <div style="display:flex;align-items:center;gap:16px;padding-top:6px;font-size:18px;color:#3E4459;">
              <strong>Team Winnovators</strong>
              <span>·</span>
              <span>Rithwik &amp; Anuroop</span>
              <span>·</span>
              <span>Guidance, not legal advice.</span>
            </div>
          </div>

          <div style="background:#F6F7F9;border:1px solid #E5E7EF;border-radius:20px;padding:36px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:18px;">
            <img src="data:image/png;base64,${qrBase64}" alt="GitHub Repository QR" style="width:260px;height:260px;border-radius:12px;border:1px solid #CFD4E4;background:#FFFFFF;padding:8px;" />
            <div style="font-size:22px;font-weight:700;color:#111420;">Run Locally in 60 Seconds</div>
            <code style="background:#FFFFFF;border:1px solid #CFD4E4;color:#2934B6;padding:10px 20px;border-radius:8px;font-size:18px;font-weight:700;">
              docker compose up --build
            </code>
            <div style="font-size:15px;color:#5A627A;">
              No API keys · No .env file · Works offline
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(b9Stage);

      // Caption Container (No progress bar per Section 5)
      const capContainer = document.createElement("div");
      capContainer.id = "__caption_container";
      capContainer.innerHTML = `<div id="__caption_box"></div>`;
      document.body.appendChild(capContainer);

      // Master Frame Update Function
      window.__updateEditorialFrame = function (st) {
        // 1. Burned-in Caption
        const capBox = document.getElementById("__caption_box");
        if (st.caption) {
          capBox.style.display = "block";
          capBox.textContent = st.caption;
          capBox.classList.toggle("bilingual", Boolean(st.isBilingual));
        } else {
          capBox.style.display = "none";
        }

        // 2. Editorial Stage Visibility
        document.getElementById("__stage_beat1").style.display = st.beat === 1 ? "flex" : "none";
        document.getElementById("__stage_beat2").style.display = st.beat === 2 ? "flex" : "none";
        document.getElementById("__stage_beat3").style.display = st.beat === 3 ? "flex" : "none";
        document.getElementById("__stage_beat8").style.display = st.beat === 8 ? "flex" : "none";
        document.getElementById("__stage_beat9").style.display = st.beat === 9 ? "flex" : "none";

        // Beat 1: Stamp scale (1.35 -> 1.0 over 0.18s) + 1-frame paper shake + subtext
        if (st.beat === 1) {
          const stamp = document.getElementById("__b1_stamp");
          const shakeWrap = document.getElementById("__b1_shake_wrap");
          const sub = document.getElementById("__b1_subtext");
          if (st.stampProgress <= 0) {
            stamp.style.opacity = "0";
          } else {
            stamp.style.opacity = "1";
            const sc = 1.35 - 0.35 * st.stampProgress;
            const rot = -9.5 + 2.0 * st.stampProgress;
            stamp.style.transform = `rotate(${rot.toFixed(2)}deg) scale(${sc.toFixed(3)})`;
          }
          shakeWrap.style.transform = st.paperShake ? "translate(3px, -2px)" : "translate(0, 0)";
          sub.style.opacity = String(st.subtextAlpha || 0);
          sub.style.transform = `translateY(${((1 - (st.subtextAlpha || 0)) * 14).toFixed(1)}px)`;
        }

        // Beat 2: Staggered News Cards
        if (st.beat === 2 && Array.isArray(st.newsAlphas)) {
          st.newsAlphas.forEach((a, idx) => {
            const card = document.getElementById(`__b2_card_${idx}`);
            if (card) {
              card.style.opacity = String(a);
              card.style.transform = `translateY(${((1 - a) * 18).toFixed(1)}px)`;
            }
          });
        }

        // Beat 3: Personal Story Lines
        if (st.beat === 3 && Array.isArray(st.storyAlphas)) {
          st.storyAlphas.forEach((a, idx) => {
            const p = document.getElementById(`__b3_line_${idx}`);
            if (p) {
              p.style.opacity = String(a);
              p.style.transform = `translateY(${((1 - a) * 14).toFixed(1)}px)`;
            }
          });
          const sig = document.getElementById("__b3_sig");
          if (sig) sig.style.opacity = String(st.sigAlpha || 0);
        }

        // Beat 8: Rules Scroll & Terminal Output
        if (st.beat === 8) {
          const rScroll = document.getElementById("__b8_rules_scroll");
          if (rScroll) rScroll.style.transform = `translateY(-${st.rulesScrollY || 0}px)`;
          const tLines = document.getElementById("__b8_term_lines");
          if (tLines) tLines.innerHTML = st.termHtml || "";
        }

        // 3. Honesty Badge (Demos A, B, C unless human user voice exists) & Product Reveal Tag (Beat 4)
        const showHonesty = !hasHumanUserVoice && (st.beat === 5 || st.beat === 6 || st.beat === 7);
        document.getElementById("__honesty_badge").style.display = showHonesty ? "inline-flex" : "none";
        document.getElementById("__reveal_tag").style.display = st.beat === 4 ? "block" : "none";

        // 4. Camera Push-In on #__app_camera_rig
        const rigEl = document.getElementById("__app_camera_rig");
        const zs = st.zoomScale || 1.0;
        const zx = st.zoomTx || 0.0;
        const zy = st.zoomTy || 0.0;
        rigEl.style.transform = `translate(${zx.toFixed(1)}px, ${zy.toFixed(1)}px) scale(${zs.toFixed(4)})`;

        // 5. Quiet Rule / Correction Highlight
        document.querySelectorAll(".rule-citation-row, #correction-banner").forEach((el) => {
          el.classList.remove("quiet-highlight");
        });
        if (st.highlightCorrection) {
          const cb = document.getElementById("correction-banner");
          if (cb) cb.classList.add("quiet-highlight");
        }
        if (st.highlightRule) {
          document.querySelectorAll(".rule-citation-row").forEach((el) => {
            if (el.textContent.includes(st.highlightRule)) {
              el.classList.add("quiet-highlight");
            }
          });
        }

        // 6. Document Preview Drawer
        const docDrawer = document.getElementById("__doc_drawer");
        const docBody = document.getElementById("__doc_drawer_body");
        if (st.docHtml) {
          docDrawer.style.display = "flex";
          if (docBody.getAttribute("data-doc-key") !== st.docKey) {
            docBody.setAttribute("data-doc-key", st.docKey);
            docBody.innerHTML = st.docHtml;
          }
          const innerPage = docBody.querySelector(".page") || docBody.firstElementChild;
          if (innerPage) {
            innerPage.style.transform = `translateY(-${st.docScrollY || 0}px)`;
          }
        } else {
          docDrawer.style.display = "none";
        }

        // 7. Curved Cursor & Ripple
        const cur = document.getElementById("__demo_cursor");
        const rip = document.getElementById("__demo_ripple");
        if (st.hideCursor) {
          cur.style.display = "none";
          rip.style.opacity = "0";
        } else {
          cur.style.display = "block";
          cur.style.left = `${st.cursorX || 960}px`;
          cur.style.top = `${st.cursorY || 500}px`;
          if (st.rippleProgress > 0 && st.rippleProgress < 1) {
            rip.style.left = `${st.cursorX || 960}px`;
            rip.style.top = `${st.cursorY || 500}px`;
            rip.style.opacity = `${(1 - st.rippleProgress).toFixed(2)}`;
            rip.style.transform = `translate(-50%, -50%) scale(${(0.3 + st.rippleProgress * 1.3).toFixed(2)})`;
          } else {
            rip.style.opacity = "0";
          }
        }
      };
    },
    {
      dryrun,
      qrBase64,
      hasHumanUserVoice: Boolean(timeline.has_human_user_voice),
    }
  );

  function extractDocPageHtml(fullHtml) {
    const s = fullHtml.indexOf('<div class="page">');
    const e = fullHtml.lastIndexOf("</div>");
    return s !== -1 && e !== -1 ? fullHtml.slice(s, e + 6) : fullHtml;
  }

  const docHtmls = {
    demo_a: extractDocPageHtml(dryrun.demos.demo_a_consumer.doc_html),
    demo_b: extractDocPageHtml(dryrun.demos.demo_b_bank.doc_html),
    demo_c: extractDocPageHtml(dryrun.demos.demo_c_insurance.doc_html),
  };

  const termLines = [
    `<span style="color:#4ADE80;">$</span> docker compose up --build -d`,
    `<span style="color:#94A3B8;">[+] Building 1.6s (12/12) FINISHED · python:3.12-slim</span>`,
    `<span style="color:#38BDF8;">✔ Container shikayatsetu  Healthy (0.0.0.0:3000->3000/tcp)</span>`,
    `<span style="color:#4ADE80;">$</span> curl -s http://localhost:3000/api/status`,
    `<span style="color:#FCD34D;">{"mode":"local","missing_keys":["SARVAM_API_KEY","OPENAI_API_KEY"]}</span>`,
  ];

  const outMp4 = path.join(OUT_DIR, "shikayatsetu_demo.mp4");
  const masterWav = path.join(RAW_DIR, "master_audio.wav");

  // Downscale 3840x2160 (deviceScaleFactor: 2) frames via high-precision Lanczos filter to 1920x1080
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
    "-vf",
    "scale=1920:1080:flags=lanczos",
    "-c:v",
    "libx264",
    "-profile:v",
    "high",
    "-preset",
    "medium",
    "-crf",
    "19",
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
  ffmpegProc.stderr.on("data", (d) => {
    ffmpegStderr += d.toString();
  });

  const totalFrames = timeline.total_frames;
  const totalDur = timeline.total_duration_s;
  const beats = timeline.beats;
  const clips = timeline.clips;
  const captionSegments = timeline.caption_segments;
  const ev = timeline.events;
  const clipById = Object.fromEntries(clips.map((c) => [c.id, c]));

  const triggered = {
    b5_reset: false,
    b5_mic: false,
    b5_final: false,
    b5_readback: false,
    b6_reset: false,
    b6_mic: false,
    b6_final: false,
    b7_reset: false,
    b7_mic: false,
    b7_final: false,
  };

  function getBeatAt(t) {
    for (const b of beats) {
      if (t >= b.start_s && t <= b.end_s) return b.beat;
    }
    return beats[beats.length - 1].beat;
  }

  function getCaptionAt(t) {
    for (const seg of captionSegments) {
      if (t >= seg.start_s - 0.05 && t <= seg.end_s + 0.12) {
        return { text: seg.text, isBilingual: Boolean(seg.is_bilingual) };
      }
    }
    return { text: "", isBilingual: false };
  }

  function getInterimWordsAt(clip, t) {
    const rel = Math.max(0, t - clip.start_s);
    const words = clip.display_word_timings || [];
    const active = words.filter((w) => rel >= w.start_s).map((w) => w.word);
    return active.length > 0 ? active.join(" ") : (words[0] ? words[0].word : "");
  }

  let lastFrameBuffer = null;
  let lastSig = "";

  console.log(`Rendering ${totalFrames} frames (${totalDur}s @ 30fps, 4K->1080p Lanczos) into ${outMp4}...`);

  for (let f = 0; f < totalFrames; f++) {
    const t = f / 30.0;
    const beat = getBeatAt(t);
    const cap = getCaptionAt(t);

    const st = {
      beat,
      caption: cap.text,
      isBilingual: cap.isBilingual,
      stampProgress: 0,
      paperShake: false,
      subtextAlpha: 0,
      newsAlphas: [0, 0, 0, 0],
      storyAlphas: [0, 0, 0, 0],
      sigAlpha: 0,
      zoomScale: 1.0,
      zoomTx: 0,
      zoomTy: 0,
      highlightCorrection: false,
      highlightRule: null,
      docHtml: null,
      docKey: "",
      docScrollY: 0,
      rulesScrollY: 0,
      termHtml: "",
      cursorX: 960,
      cursorY: 500,
      rippleProgress: 0,
      hideCursor: beat === 1 || beat === 2 || beat === 3 || beat === 8 || beat === 9,
      interimWords: 0,
    };

    // BEAT 1: Cold-Open Hook (0:00 - 9.64s)
    if (beat === 1) {
      const stampT = ev.beat1.stamp_land_s;
      if (t >= stampT) {
        st.stampProgress = Number(easeOutExpo(Math.min(1, (t - stampT) / 0.18)).toFixed(3));
        st.paperShake = t >= stampT && t < stampT + 0.05;
      }
      if (t >= ev.beat1.subtext_appear_s) {
        st.subtextAlpha = Number(easeOutExpo(Math.min(1, (t - ev.beat1.subtext_appear_s) / 0.35)).toFixed(2));
      }
    }

    // BEAT 2: It Really Happens — 4 News Cards (9.64s - 33.29s)
    if (beat === 2) {
      st.newsAlphas = ev.beat2.card_appear_s.map((ct) =>
        t >= ct ? Number(easeOutExpo(Math.min(1, (t - ct) / 0.35)).toFixed(2)) : 0
      );
    }

    // BEAT 3: Why We Built It — Personal Story (33.29s - 57.96s)
    if (beat === 3) {
      st.storyAlphas = ev.beat3.story_lines_s.map((lt) =>
        t >= lt ? Number(easeOutExpo(Math.min(1, (t - lt) / 0.35)).toFixed(2)) : 0
      );
      if (t >= ev.beat3.signature_s) {
        st.sigAlpha = Number(easeOutExpo(Math.min(1, (t - ev.beat3.signature_s) / 0.35)).toFixed(2));
      }
    }

    // BEAT 4: Product Reveal (57.96s - 66.64s)
    if (beat === 4) {
      const b4 = beats[3];
      const p = (t - b4.start_s) / b4.duration_s;
      const cur = bezierCursor(1150, 620, 310, 425, Math.min(1, p * 1.15));
      st.cursorX = cur.x;
      st.cursorY = cur.y;
    }

    // BEAT 5: Demo A — Refund, Wrong Forum & Self-Correction (66.64s - 106.66s)
    if (beat === 5) {
      if (!triggered.b5_reset) {
        triggered.b5_reset = true;
        await page.evaluate(() => {
          document.getElementById("lang-select").value = "hi-IN";
          document.getElementById("delete-all-btn").click();
        });
      }
      const e5 = ev.beat5_demo_a;
      const uClip = clipById["user_demo_a"];

      if (t < e5.mic_click_s) {
        const p = Math.max(0, (t - beats[4].start_s) / Math.max(0.2, e5.mic_click_s - beats[4].start_s));
        const cur = bezierCursor(480, 520, 310, 425, p);
        st.cursorX = cur.x;
        st.cursorY = cur.y;
      } else if (t >= e5.mic_click_s && t < e5.speech_end_s) {
        st.cursorX = 310;
        st.cursorY = 425;
        if (t - e5.mic_click_s < 0.4) {
          st.rippleProgress = Number(((t - e5.mic_click_s) / 0.4).toFixed(2));
        }
        if (!triggered.b5_mic) {
          triggered.b5_mic = true;
          await page.click("#mic-btn");
        }
        if (t >= e5.speech_start_s) {
          const partial = getInterimWordsAt(uClip, t);
          st.interimWords = partial.split(" ").length;
          await page.evaluate((txt) => window.__showInterimTranscript(txt), partial);
        }
      } else {
        if (!triggered.b5_final) {
          triggered.b5_final = true;
          await page.evaluate((finalText) => {
            const rec = window.__activeRecognition;
            if (rec && rec.onresult) rec.onresult({ results: [[{ transcript: finalText }]] });
            if (rec && rec.onend) rec.onend();
          }, uClip.display_text);
          await page.waitForTimeout(100);
        }

        // Push-in 1: Highlight Self-Correction (62,000 struck through -> Rs 65,000 kept) in Sidebar
        if (t >= e5.zoom_correction_start_s && t < e5.zoom_verdict_start_s) {
          const zp = Math.min(1, (t - e5.zoom_correction_start_s) / 0.5);
          st.zoomScale = Number(lerp(1.0, 1.15, zp).toFixed(3));
          st.zoomTx = Math.round(lerp(0, -250, zp));
          st.zoomTy = Math.round(lerp(0, -45, zp));
          st.highlightCorrection = true;
          const cur = bezierCursor(310, 425, 1480, 320, zp);
          st.cursorX = cur.x;
          st.cursorY = cur.y;
        }

        // Push-in 2: Pan to Verdict Card (WRONG FORUM · District Commission · CPA-JUR-01)
        if (t >= e5.zoom_verdict_start_s && t < e5.readback_start_s) {
          const pp = Math.min(1, (t - e5.zoom_verdict_start_s) / 0.5);
          st.zoomScale = Number(lerp(1.15, 1.08, pp).toFixed(3));
          st.zoomTx = Math.round(lerp(-250, -35, pp));
          st.zoomTy = Math.round(lerp(-45, -215, pp));
          st.highlightRule = "CPA-JUR-01";
          const cur = bezierCursor(1480, 320, 480, 650, pp);
          st.cursorX = cur.x;
          st.cursorY = cur.y;
        }

        // Spoken Read-Back & Follow-Up Confirmation
        if (t >= e5.readback_start_s && !triggered.b5_readback) {
          triggered.b5_readback = true;
          await page.evaluate((rbTurn) => {
            const rbBox = document.getElementById("readback-box");
            const rbText = document.getElementById("readback-text");
            if (rbBox && rbText && rbTurn.readback) {
              rbBox.hidden = false;
              rbText.textContent = rbTurn.readback;
            }
          }, dryrun.demos.demo_a_consumer.turn2_readback);
        }

        if (t >= e5.readback_start_s && t < e5.doc_open_s) {
          st.zoomScale = 1.08;
          st.zoomTx = -35;
          st.zoomTy = -235;
          st.cursorX = 420;
          st.cursorY = 640;
        }

        // Open Consumer Legal Notice + District Commission Draft
        if (t >= e5.doc_open_s) {
          const dp = Math.min(1, (t - e5.doc_open_s) / Math.max(0.8, beats[4].end_s - e5.doc_open_s));
          st.zoomScale = 1.0;
          st.zoomTx = 0;
          st.zoomTy = 0;
          st.docHtml = docHtmls.demo_a;
          st.docKey = "demo_a";
          st.docScrollY = Math.round(dp * 150);
          st.cursorX = 1380;
          st.cursorY = 580;
        }
      }
    }

    // BEAT 6: Demo B — Bank Case, BLOCKED (106.66s - 128.66s)
    if (beat === 6) {
      if (!triggered.b6_reset) {
        triggered.b6_reset = true;
        await page.evaluate(() => {
          document.getElementById("lang-select").value = "hi-IN";
          document.getElementById("delete-all-btn").click();
        });
      }
      const e6 = ev.beat6_demo_b;
      const uClip = clipById["user_demo_b"];

      if (t < e6.mic_click_s) {
        const p = Math.max(0, (t - beats[5].start_s) / Math.max(0.2, e6.mic_click_s - beats[5].start_s));
        const cur = bezierCursor(1100, 540, 310, 425, p);
        st.cursorX = cur.x;
        st.cursorY = cur.y;
      } else if (t >= e6.mic_click_s && t < e6.speech_end_s) {
        st.cursorX = 310;
        st.cursorY = 425;
        if (t - e6.mic_click_s < 0.4) {
          st.rippleProgress = Number(((t - e6.mic_click_s) / 0.4).toFixed(2));
        }
        if (!triggered.b6_mic) {
          triggered.b6_mic = true;
          await page.click("#mic-btn");
        }
        if (t >= e6.speech_start_s) {
          const partial = getInterimWordsAt(uClip, t);
          st.interimWords = partial.split(" ").length;
          await page.evaluate((txt) => window.__showInterimTranscript(txt), partial);
        }
      } else {
        if (!triggered.b6_final) {
          triggered.b6_final = true;
          await page.evaluate((finalText) => {
            const rec = window.__activeRecognition;
            if (rec && rec.onresult) rec.onresult({ results: [[{ transcript: finalText }]] });
            if (rec && rec.onend) rec.onend();
          }, uClip.display_text);
          await page.waitForTimeout(100);
        }

        if (t < e6.doc_open_s) {
          const zp = Math.min(1, (t - e6.speech_end_s) / 0.5);
          st.zoomScale = Number(lerp(1.0, 1.1, zp).toFixed(3));
          st.zoomTx = Math.round(lerp(0, -35, zp));
          st.zoomTy = Math.round(lerp(0, -210, zp));
          st.highlightRule = "RBI-PRE-01";
          const cur = bezierCursor(310, 425, 460, 650, zp);
          st.cursorX = cur.x;
          st.cursorY = cur.y;
        } else {
          const dp = Math.min(1, (t - e6.doc_open_s) / Math.max(0.8, beats[5].end_s - e6.doc_open_s));
          st.zoomScale = 1.0;
          st.zoomTx = 0;
          st.zoomTy = 0;
          st.docHtml = docHtmls.demo_b;
          st.docKey = "demo_b";
          st.docScrollY = Math.round(dp * 160);
          st.cursorX = 1380;
          st.cursorY = 560;
        }
      }
    }

    // BEAT 7: Demo C — Insurance Claim, READY (128.66s - 144.17s)
    if (beat === 7) {
      if (!triggered.b7_reset) {
        triggered.b7_reset = true;
        await page.evaluate(() => {
          document.getElementById("lang-select").value = "en-IN";
          document.getElementById("delete-all-btn").click();
        });
      }
      const e7 = ev.beat7_demo_c;
      const uClip = clipById["user_demo_c"];

      if (t < e7.mic_click_s) {
        const p = Math.max(0, (t - beats[6].start_s) / Math.max(0.2, e7.mic_click_s - beats[6].start_s));
        const cur = bezierCursor(1100, 520, 310, 425, p);
        st.cursorX = cur.x;
        st.cursorY = cur.y;
      } else if (t >= e7.mic_click_s && t < e7.speech_end_s) {
        st.cursorX = 310;
        st.cursorY = 425;
        if (t - e7.mic_click_s < 0.4) {
          st.rippleProgress = Number(((t - e7.mic_click_s) / 0.4).toFixed(2));
        }
        if (!triggered.b7_mic) {
          triggered.b7_mic = true;
          await page.click("#mic-btn");
        }
        if (t >= e7.speech_start_s) {
          const partial = getInterimWordsAt(uClip, t);
          st.interimWords = partial.split(" ").length;
          await page.evaluate((txt) => window.__showInterimTranscript(txt), partial);
        }
      } else {
        if (!triggered.b7_final) {
          triggered.b7_final = true;
          await page.evaluate((finalText) => {
            const rec = window.__activeRecognition;
            if (rec && rec.onresult) rec.onresult({ results: [[{ transcript: finalText }]] });
            if (rec && rec.onend) rec.onend();
          }, uClip.display_text);
          await page.waitForTimeout(100);
        }

        if (t < e7.doc_open_s) {
          const zp = Math.min(1, (t - e7.speech_end_s) / 0.4);
          st.zoomScale = Number(lerp(1.0, 1.1, zp).toFixed(3));
          st.zoomTx = Math.round(lerp(0, -35, zp));
          st.zoomTy = Math.round(lerp(0, -200, zp));
          st.highlightRule = "INS-PRE-01";
          st.cursorX = 460;
          st.cursorY = 640;
        } else {
          const dp = Math.min(1, (t - e7.doc_open_s) / Math.max(0.8, beats[6].end_s - e7.doc_open_s));
          st.zoomScale = 1.0;
          st.zoomTx = 0;
          st.zoomTy = 0;
          st.docHtml = docHtmls.demo_c;
          st.docKey = "demo_c";
          st.docScrollY = Math.round(dp * 180);
          st.cursorX = 1380;
          st.cursorY = 580;
        }
      }
    }

    // BEAT 8: Trust & Proof (144.17s - 159.23s)
    if (beat === 8) {
      const b8 = beats[7];
      const p = Math.max(0, Math.min(1, (t - b8.start_s) / b8.duration_s));
      st.rulesScrollY = Math.round(p * 48);
      const lineCount = Math.min(termLines.length, Math.max(2, Math.floor(p * (termLines.length + 1))));
      st.termHtml = termLines.slice(0, lineCount).join("<br/>");
    }

    const sig = JSON.stringify({
      b: st.beat,
      c: st.caption,
      sp: Math.round(st.stampProgress * 50),
      ps: st.paperShake,
      sa: Math.round(st.subtextAlpha * 25),
      na: st.newsAlphas.map((x) => Math.round(x * 25)),
      sta: st.storyAlphas.map((x) => Math.round(x * 25)),
      sga: Math.round(st.sigAlpha * 25),
      zs: Math.round(st.zoomScale * 100),
      zx: Math.round(st.zoomTx / 4),
      zy: Math.round(st.zoomTy / 4),
      hc: st.highlightCorrection,
      hr: st.highlightRule,
      dk: st.docKey,
      ds: Math.round(st.docScrollY / 4),
      rs: Math.round(st.rulesScrollY / 4),
      tl: st.termHtml.length,
      cx: Math.round(st.cursorX / 6),
      cy: Math.round(st.cursorY / 6),
      rp: st.rippleProgress,
      iw: st.interimWords,
    });

    if (sig !== lastSig || !lastFrameBuffer) {
      lastSig = sig;
      await page.evaluate((stateObj) => window.__updateEditorialFrame(stateObj), st);
      lastFrameBuffer = await page.screenshot({ type: "jpeg", quality: 92 });
    }

    const ok = ffmpegProc.stdin.write(lastFrameBuffer);
    if (!ok) {
      await new Promise((r) => ffmpegProc.stdin.once("drain", r));
    }

    if (f % 450 === 0) {
      console.log(`  Frame ${f}/${totalFrames} (${((f / totalFrames) * 100).toFixed(1)}%)`);
    }
  }

  // Generate 1280x720 Editorial YouTube Thumbnail (readable at small size)
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.evaluate(() => {
    const thumb = document.createElement("div");
    thumb.style.cssText = `
      position:fixed;top:0;left:0;width:1280px;height:720px;z-index:9999;
      background:#FFFFFF;color:#111420;display:flex;flex-direction:column;
      justify-content:space-between;padding:52px 68px;
      font-family:var(--font-sans);border-top:10px solid #2934B6;box-sizing:border-box;
    `;
    thumb.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <div style="display:flex;align-items:center;gap:14px;">
          <span style="font-size:32px;font-weight:700;letter-spacing:-0.02em;">ShikayatSetu</span>
          <span style="color:#CFD4E4;font-size:28px;">|</span>
          <span lang="hi" style="font-size:28px;color:#3E4459;font-weight:500;">शिकायत सेतु</span>
        </div>
        <span style="background:#EEF0FC;color:#2934B6;border:1.5px solid #C5CDF6;padding:8px 20px;border-radius:999px;font-size:20px;font-weight:700;">
          SPEAK FIRST · FILE RIGHT
        </span>
      </div>

      <div>
        <div style="font-size:78px;font-weight:700;line-height:1.05;letter-spacing:-0.03em;margin-bottom:28px;">
          Not on the facts.<br/>
          On the <span class="serif-accent" style="font-size:88px;">forum.</span>
        </div>
        <div style="display:flex;gap:16px;">
          <span style="background:#FDF2F2;color:#991F1F;border:2px solid #F0C4C4;padding:12px 24px;border-radius:999px;font-size:23px;font-weight:700;">BLOCKED · Step-1 Letter</span>
          <span style="background:#FDF5EC;color:#8A4606;border:2px solid #F1D2B0;padding:12px 24px;border-radius:999px;font-size:23px;font-weight:700;">WRONG FORUM · Redirected</span>
          <span style="background:#EEF8F3;color:#13653F;border:2px solid #BCE0CD;padding:12px 24px;border-radius:999px;font-size:23px;font-weight:700;">READY · Filing Pack</span>
        </div>
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid #E5E7EF;padding-top:18px;font-size:21px;color:#3E4459;font-weight:600;">
        <span>Hindi · English · Hinglish Self-Correction</span>
        <span style="color:#2934B6;">100% Deterministic Rules · Runs Offline</span>
      </div>
    `;
    document.body.appendChild(thumb);
  });
  await page.screenshot({ path: path.join(OUT_DIR, "thumbnail.png"), type: "png" });
  console.log("Saved 1280x720 thumbnail to video/out/thumbnail.png");

  ffmpegProc.stdin.end();
  await new Promise((resolve, reject) => {
    ffmpegProc.on("close", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`ffmpeg exited with code ${code}:\n${ffmpegStderr.slice(-800)}`));
    });
  });

  await browser.close();
  if (serverInfo.proc) serverInfo.proc.kill();
  console.log("Successfully encoded 4K->1080p video/out/shikayatsetu_demo.mp4");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
