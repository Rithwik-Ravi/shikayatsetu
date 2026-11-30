# ShikayatSetu · शिकायत सेतु

**A voice-first complaint pre-flight for India that checks the right forum, mandatory first steps, and statutory deadlines before you file — then drafts the English document.**

[![ShikayatSetu CI](https://github.com/Rithwik-Ravi/shikayatsetu/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-2934B6)
![FastAPI](https://img.shields.io/badge/FastAPI-0.135.2-13653F)
![License: MIT](https://img.shields.io/badge/License-MIT-3E4459)
[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FRithwik-Ravi%2Fshikayatsetu)

> **Live app (Vercel):** **[https://shikayatsetu.vercel.app](https://shikayatsetu.vercel.app)**  
> **Demo video:** Reproducible 2:47 YC-style 1080p MP4 pipeline in [`video/`](video/README.md) (`bash video/build.sh --voice auto`) · Metadata & chapters in [`video/out/youtube.txt`](video/out/youtube.txt)  
> **Team:** **Winnovators** — Rithwik, Anuroop

---

## The Problem

In India, people with valid banking, insurance, and consumer grievances routinely lose their cases before the merits are ever examined. They are turned away at the threshold because the complaint went to the wrong forum, skipped a mandatory written first step, or arrived after a statutory deadline.

The rules governing pecuniary jurisdiction, waiting windows, and time limits are public, but they are scattered across statutory notifications and regulatory schemes written for lawyers. Most complainants only discover these procedural traps when they receive a dismissal order months later.

### In the News and in the Courts

| Outlet | Date | What Happened (Paraphrase) | Source Link |
| :--- | :---: | :--- | :--- |
| **ETV Bharat** | `2026-11-16` | When a private insurer argued that a widow's rejected life-insurance claim belonged in a higher forum outside the Raipur District Commission's authority, the commission ruled that pecuniary jurisdiction is determined strictly by the consideration (premium) paid rather than the policy payout sought. | [Read report](https://www.etvbharat.com/en/state/one-day-two-verdicts-by-chhattisgarh-consumer-commission-that-raise-hopes-for-health-life-insurance-claimants-denied-by-insurers-enn26111604552) |
| **Bar & Bench** | `2026-10-24` | The Jammu & Kashmir and Ladakh High Court had to step in after the State Consumer Disputes Redressal Commission dismissed an insurance complainant's case at the threshold for lack of pecuniary jurisdiction without adjudicating the merits of the dispute. | [Read report](https://www.barandbench.com/news/pre-2019-consumer-claims-above-50-lakh-maintainable-before-state-commission-jk-high-court) |
| **The Tribune** | `2018-11-25` | A consumer whose postpaid internet plan was abruptly disconnected without a refund tried to skip the District Forum by demanding an exaggerated compensation amount in the State Commission, resulting in dismissal of his complaint and an order to pay legal-aid costs that was upheld by the National Commission. | [Read report](https://www.tribuneindia.com/news/archive/features/consumers-beware-687311) |
| **Verdictum · Supreme Court** | `2026-08-21` | The Supreme Court directed the Union Government to explain operational anomalies arising from the Consumer Protection Act provision that locks District, State, and National Commission jurisdiction to the value of consideration paid rather than the compensation claimed. | [Read report](https://www.verdictum.in/supreme-court/centre-response-on-anomalies-in-consumer-fora-pecuniary-jurisdiction-2019-act-1620355) |
| **Verdictum · Delhi High Court** | `2025-11-28` | In *Sarwar Raza v. Ombudsman, Reserve Bank of India*, the Delhi High Court held that banking customer grievances over unauthorised transactions cannot be closed through perfunctory, automated rejection orders without reasoned scrutiny. | [Read report](https://www.verdictum.in/court-updates/high-courts/delhi-high-court/sarwar-raza-v-ombudsman-reserve-bank-of-india-anr-2025dhc10520-1599393) |
| **Reserve Bank of India · RB-IOS 2026** | `2026-07-01` | Under the Reserve Bank - Integrated Ombudsman Scheme, 2026, a banking complaint is non-maintainable and rejected at the outset if the customer did not first submit a written grievance to the regulated entity and wait through the mandatory reply window, or if the customer escalates after the post-reply limitation window expires. | [Read official FAQ](https://www.rbi.org.in/Scripts/FAQView.aspx?Id=153) |

*(Full verification details are tracked in [`docs/NEWS.md`](docs/NEWS.md).)*

---

## Why We Built This

When we began looking into how ordinary people in India pursue banking, insurance, and consumer complaints, we kept encountering the same painful outcome in court reports and consumer helpline cases. A person has a genuine grievance — money debited without authorisation, a health claim turned down after hospitalisation, or a faulty product that a seller refuses to replace — and files directly with the Ombudsman or a higher Consumer Commission expecting a fair hearing on the facts.

Instead, the case fails before the facts are ever read. In banking and insurance disputes, complaints are turned away at the threshold because the customer only called a helpline instead of sending a dated written complaint to the entity and waiting through the mandatory reply period. In consumer disputes, complaints are dismissed for lack of pecuniary jurisdiction because the complainant picked the State or National Commission based on the compensation they were claiming, not knowing that the law fixes the forum strictly by the amount originally paid as consideration.

By the time a rejection notice arrives, months have passed, hope has worn thin, and the statutory limitation window has often closed for good. We realised that the barrier is not a lack of rights, but the absence of a pre-flight check before filing.

When someone is stressed after losing money, they do not think in statutory clauses or formal English pleadings; they explain what happened out loud in Hindi, English, or Hinglish, correcting themselves as they remember dates and amounts. We built ShikayatSetu so anyone can simply speak their problem, let deterministic code verify the exact rule, forum, prerequisite step, and deadline, and walk away with the right English document ready to send.

— **Rithwik & Anuroop, Team Winnovators** ([`docs/WHY.md`](docs/WHY.md))

---

## What It Does

### Main Workspace (1440px Desktop)

![ShikayatSetu Main Workspace](docs/screenshots/main_screen.png)

### Verdicts, Rules Directory, and Mobile Views

| `BLOCKED` Verdict (`RBI-PRE-01`) | `WRONG_FORUM` Verdict + Self-Correction (`CPA-JUR-01`) |
| :---: | :---: |
| ![Blocked Verdict](docs/screenshots/blocked_verdict.png) | ![Wrong Forum Verdict](docs/screenshots/wrong_forum_verdict.png) |

| Rules and Sources Directory | Mobile Responsive View (390px) |
| :---: | :---: |
| ![Rules and Sources Page](docs/screenshots/rules_page.png) | ![Mobile 390px View](docs/screenshots/mobile_390.png) |

### The Five Deterministic Verdicts

| Verdict | When It Fires | What ShikayatSetu Outputs |
| :--- | :--- | :--- |
| **`BLOCKED`** | A mandatory prerequisite was skipped (no written Step-1 complaint to the bank or insurer, fewer than 30 days elapsed with no reply, or a court case is already pending). | Step-1 Formal Grievance Letter + Date-Stamped 30-Day Escalation Reminder |
| **`WRONG_FORUM`** | The user's desired forum does not match statutory jurisdiction (for example, asking for the State Commission when consideration paid is Rs 65,000, or an insurance claim above the Ombudsman ceiling). | Pre-Litigation Legal Notice + Complaint Draft routed to the legally correct forum |
| **`TOO_LATE`** | The statutory limitation period has expired (2 years from cause of action under CPA 2019; 90 days from reply or 120 days without reply under RB-IOS 2026; 1 year under Insurance Ombudsman Rules 2017). | Pre-Litigation Legal Notice + Section 69(2) Condonation of Delay Guidance |
| **`NEED_INFO`** | No blocking rule has fired yet and a required fact is missing. | One short spoken follow-up question (`<= 12 words`) in the user's language |
| **`READY`** | All prerequisites, pecuniary thresholds, and deadlines are satisfied. | Spoken read-back of high-stakes fields (`amount`, `dates`, `party`), then full Ombudsman or Consumer Commission filing pack |

---

## Try It in 60 Seconds

**No API keys and no `.env` file are needed.**

### Option 1: Run Locally with Docker

```bash
git clone https://github.com/Rithwik-Ravi/shikayatsetu.git
cd shikayatsetu
docker compose up --build
```

Open **[http://localhost:3000](http://localhost:3000)** and click any of the four **"Try an example"** cards (or press **"Start speaking"** in Chrome).

### Option 2: Try Live on Vercel (or Deploy Your Own Fork)

- **Live Production Deployment:** **[https://shikayatsetu.vercel.app](https://shikayatsetu.vercel.app)**

The repository includes [`vercel.json`](vercel.json) and [`.vercelignore`](.vercelignore), packaging the FastAPI backend (`app/`), verified statutory rules (`rules/rules.yaml`), and zero-build frontend (`web/` + self-hosted OFL WOFF2 fonts) into a single serverless Python deployment:

1. Click **[Deploy with Vercel](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FRithwik-Ravi%2Fshikayatsetu)** (or import `Rithwik-Ravi/shikayatsetu` in the Vercel dashboard — zero environment variables required), **or**
2. Deploy from the terminal with the Vercel CLI:
   ```bash
   npx vercel --prod
   ```

---

## Why You Can Trust the Verdicts

- **The AI never decides.** All forum selection, prerequisite checks, and limitation calculations are pure Python functions in [`app/engine.py`](app/engine.py).
- **Rules as data.** Every rule lives in [`rules/rules.yaml`](rules/rules.yaml) with its `id`, `domain`, plain-language `text`, primary `source_url`, `verified` flag, and `verified_on` date.

### Verified Statutory Rules (`rules/rules.yaml`)

| Rule ID | Domain | Statutory Rule Summary | Primary Source | Verified | Verified On |
| :--- | :---: | :--- | :--- | :---: | :---: |
| `CPA-LIM-01` | `consumer` | Consumer complaint within **2 years** from the cause of action (Section 69, Consumer Protection Act, 2019). | [Consumer Affairs CP Act 2019 PDF](https://consumeraffairs.gov.in/public/upload/files/CP%20Act%202019_1732700731.pdf) | `true` | `2026-11-29` |
| `CPA-JUR-01` | `consumer` | Pecuniary jurisdiction fixed strictly by **consideration paid** (not compensation claimed): District up to Rs 50 lakh; State above Rs 50 lakh up to Rs 2 crore; National above Rs 2 crore. | [Consumer Affairs 2021 Rules Gazette PDF](https://consumeraffairs.gov.in/public/upload/files/232278_1732705181.pdf) | `true` | `2026-11-29` |
| `RBI-PRE-01` | `bank` | Under RB-IOS 2026 (Q16 & Q17), written complaint to the Regulated Entity first with proof; wait **30 days** (or RBI/NPCI/Card Network timeline, whichever is higher), unless an unsatisfactory reply arrives earlier. | [RBI RB-IOS 2026 Official FAQ](https://www.rbi.org.in/Scripts/FAQView.aspx?Id=153) | `true` | `2026-11-30` |
| `RBI-LIM-01` | `bank` | Under RB-IOS 2026 (Q16 & Q17, effective July 1, 2026), escalate within **90 days** from the entity's last communication or within **90 days** after the 30-day reply window expires (**120 days** from complaint if no reply), whichever is later. | [RBI RB-IOS 2026 Official PDF](https://www.rbi.org.in/commonman/Upload/English/FAQs/PDFs/RBIOS01072026.pdf) | `true` | `2026-11-30` |
| `RBI-COURT-01` | `bank` | Under RB-IOS 2026 (Clause 10 / Q16), not maintainable if the same grievance is pending before or decided on merits by any Court, Tribunal, Arbitrator, or judicial/quasi-judicial forum (criminal proceedings excluded). | [RBI RB-IOS 2026 Official FAQ](https://www.rbi.org.in/Scripts/FAQView.aspx?Id=153) | `true` | `2026-11-30` |
| `INS-PRE-01` | `insurance` | Written complaint to the insurer first; escalate after **1 month (30 days)** with no reply or upon rejection. | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |
| `INS-LIM-01` | `insurance` | File within **1 year** from the insurer's rejection or 1 year after the 1-month reply window expires (Rule 14, Insurance Ombudsman Rules, 2017). | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |
| `INS-VAL-01` | `insurance` | Claim value within the Insurance Ombudsman ceiling (**Rs 50 lakh** per official CIO FAQ Q9 & Q11; configurable via `INSURANCE_OMBUDSMAN_CEILING`). | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |
| `INS-COURT-01` | `insurance` | Not pending before or disposed of by any Court, Consumer Commission, or Arbitrator. | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |

### Evaluation Results (`eval/results.md`)

The 30 cases in [`eval/cases.jsonl`](eval/cases.jsonl) were written by the team (`15 dev` / `15 frozen test`) as a deterministic regression suite, not a field-accuracy claim on live wildlife audio. Extractor rules were tuned strictly on `dev`; `test` was run after code freeze.

| Split | Cases | Status Accuracy | Forum Accuracy | Joint Exact Match |
| :--- | :---: | :---: | :---: | :---: |
| **dev** | 15 | 15/15 (100.0%) | 15/15 (100.0%) | **15/15 (100.0%)** |
| **test** | 15 | 14/15 (93.3%) | 14/15 (93.3%) | **14/15 (93.3%)** |
| **Overall** | **30** | **29/30 (96.7%)** | **29/30 (96.7%)** | **29/30 (96.7%)** |

*(In held-out case `TEST-10`, the Hindi word `"ek"` in `"ek washing machine"` was parsed as `1.0` rather than an indefinite article. See [`eval/results.md`](eval/results.md) for the full 30-case table.)*

---

## How It Handles Messy Speech

Complainants frequently self-correct amounts and dates mid-sentence using markers like `"nahi nahi"`, `"matlab"`, `"sorry"`, `"actually"`, or `"ruko"`. The deterministic parser in [`app/extract.py`](app/extract.py) applies the **last value wins** rule per slot, separates consideration paid from compensation claimed, and records an audit trail:

**Spoken Input (Before):**
```text
"Maine Voltas ka AC 62 hazaar... nahi nahi, 65 hazaar mein pichle mahine kharida tha,
 woh kharab nikla aur mujhe 60 lakh compensation ke liye State Commission jaana hai."
```

**Extracted State (After):**
```json
{
  "domain": "consumer",
  "party_name": "Voltas Limited",
  "amount_paid": 65000.0,
  "amount_claimed": 6000000.0,
  "event_date": "2026-10-29",
  "desired_forum": "State Commission",
  "corrections": [
    {
      "slot": "amount_paid",
      "previous_value": 62000.0,
      "corrected_value": 65000.0,
      "marker": "nahi nahi"
    }
  ]
}
```

---

## Architecture and Fallbacks

```mermaid
flowchart LR
    subgraph Browser["Plain HTML / CSS / ES-Module JS (Self-Hosted WOFF2 Fonts)"]
        Speech["Web Speech API\n(STT & TTS)"]
        Examples["4 Example Tiles\n(No Mic Needed)"]
        UI["Two-Column Workspace\n+ Rules & Why Pages"]
    end

    subgraph Server["Single FastAPI Container (:3000 / Vercel Serverless, Stateless)"]
        API["app/main.py\n(/api/turn, /api/document, /api/rules)"]
        Extract["app/extract.py\nDeterministic Parser"]
        Adapter["app/llm_adapter.py\nOptional Slot Fallback"]
        Engine["app/engine.py\nPure Rules Engine"]
        Rules["rules/rules.yaml\nVerified Statutory Rules"]
        Docs["app/docs.py\nfpdf2 PDF + HTML Print"]
    end

    Speech -->|POST /api/turn| API
    Examples -->|POST /api/turn| API
    API --> Extract
    Extract -.->|Only if optional key set| Adapter
    Extract -->|ComplaintState| Engine
    Rules --> Engine
    Engine -->|Verdict + Readback| API
    API --> UI
    UI -->|POST /api/document| Docs
```

| Layer | Default (No Keys / Offline-Ready) | Optional Upgrade | Fallback Behaviour |
| :--- | :--- | :--- | :--- |
| **Speech-to-Text** | Browser `SpeechRecognition` / `webkitSpeechRecognition` | Cloud ASR (`SARVAM_API_KEY`) | Inline notice shown on unsupported browsers; 4 example cards and keyboard input remain usable. |
| **Text-to-Speech** | Browser `speechSynthesis` | Cloud TTS | Degrades silently to `aria-live` transcript, read-back card, and visual status chips. |
| **Fact Extraction** | Deterministic Hindi/English/Hinglish parser (`app/extract.py`) | `app/llm_adapter.py` (`OPENAI_API_KEY`) | 4s timeout + `try/except`; always returns deterministic `ComplaintState`. |
| **Verdict Engine** | Pure Python evaluation (`app/engine.py`) of `rules/rules.yaml` | **None** (LLMs never make decisions) | Covered by 79 deterministic unit and boundary tests (`pytest`). |
| **Documents** | Local `fpdf2` PDF + Printable HTML view (`app/docs.py`) | None required | Uses bracketed placeholders `[Your full name]` and sanitizes Unicode safely. |
| **Typography & Assets** | Self-hosted OFL WOFF2 fonts (`web/fonts/`) + inline SVGs | None required | Zero runtime CDN or external network requests. |

---

## Automated YC-Style Demo Video Pipeline (`video/`)

The [`video/`](video/README.md) folder contains a fully automated 9-beat video pipeline that captures the live running app at `3840x2160` (`deviceScaleFactor: 2`), downscales via Lanczos to `1920x1080` (`30 fps`, H.264 High, `-16 LUFS` EBU R128 audio), and outputs `video/out/shikayatsetu_demo.mp4`, word-timed bilingual captions (`video/out/shikayatsetu_demo.srt`), `1280x720` thumbnail (`video/out/thumbnail.png`), and YouTube metadata (`video/out/youtube.txt`):

```bash
bash video/build.sh --voice auto
```

To replace any narrator line (especially the founder story lines `line_07..line_10`) with your own voice, follow the numbered teleprompter script in [`video/RECORD_ME.md`](video/RECORD_ME.md), drop `line_NN.wav` into `video/voice/human/`, and re-run `bash video/build.sh --voice auto`.

---

## Limitations and Roadmap

- **Extraction Languages:** Browser STT/TTS supports `hi-IN`, `en-IN`, `ta-IN`, `te-IN`, `mr-IN`, and `bn-IN`, while deterministic slot extraction currently supports **Hindi, English, and Hinglish** (Roman and Devanagari).
- **Indefinite Article `"ek"` Ambiguity:** When an utterance contains `"ek <noun>"` (`TEST-10`) without a price, the parser can interpret `"ek"` as `1.0`.
- **Roadmap:** Add regional number/date grammars for Tamil, Telugu, Marathi, and Bengali; WhatsApp voice-note intake; lawyer-audited rule packs for RERA and Telecom; and assisted-filing pilots with Common Service Centres (CSCs) and law-school legal-aid clinics.

---

## Disclaimer, Licence, and Credits

- **Disclaimer:** **Guidance, not legal advice.** Always verify limitation dates and jurisdiction facts with a qualified legal practitioner or legal-aid clinic before filing formal proceedings. Browser speech recognition may send audio to your browser vendor; this server is stateless and stores nothing.
- **Licence:** [MIT License](LICENSE).
- **Credits:** Built by **Team Winnovators** (Rithwik, Anuroop) for the Scaler x Wispr Flow *"Build for Bharat / India Runs on Voice"* Hackathon.
