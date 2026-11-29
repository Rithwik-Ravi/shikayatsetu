# ShikayatSetu (शिकायत सेतु)

**A voice-first, deterministic complaint pre-flight for India that tells aggrieved citizens the right forum, any mandatory first step they skipped, and whether they are still in time — then generates the ready-to-file statutory document.**

[![ShikayatSetu CI](https://github.com/Rithwik-Ravi/shikayatsetu/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.135.2-009688?logo=fastapi&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

> **Demo video:** `<ADD YOUTUBE LINK>`  
> **Live link:** `<ADD LINK OR REMOVE>`  
> **Team:** `<ADD NAMES>`

---

## The Problem

Indian consumers facing unauthorised bank debits, rejected health or life insurance claims, or defective goods frequently lose months because their complaint is rejected on procedural technicalities before the merits are ever heard. Banking and insurance ombudsmen require a mandatory written Step-1 complaint to the regulated entity and a 30-day waiting window before escalation, yet aggrieved citizens routinely approach the ombudsman directly and get turned away. In consumer disputes, citizens often file in the wrong commission because they calculate jurisdiction from the compensation they are demanding rather than the actual consideration they paid. Limitation clocks also run quietly in the background, barring otherwise valid claims that cross statutory one-year or two-year deadlines. Most first-time complainants think and speak naturally in Hindi, English, or code-switched Hinglish with mid-sentence self-corrections, while formal redressal forums require structured English filings citing the right statutory rules.

---

## What It Does

![ShikayatSetu Main Screen](docs/screenshots/main_screen.png)

### The 8-Step Voice Pre-Flight Flow

```mermaid
flowchart TD
    S1["1. Speak Complaint\n(Hindi, English, or Hinglish)"] --> S2["2. Extract Facts & Self-Corrections\n(Deterministic Indian Number & Date Parser)"]
    S2 --> S3["3. Run Deterministic Rules Engine\n(Evaluates rules/rules.yaml — Zero LLM Decisions)"]
    S3 --> S4["4. Early Blocking Check\n(Return BLOCKED / WRONG_FORUM / TOO_LATE immediately if triggered)"]
    S4 --> S5["5. Ask ONE Short Spoken Follow-Up\n(<= 12 words per missing slot in user's language)"]
    S5 --> S6["6. High-Stakes Spoken Read-Back\n(Amount in words, dates, and opposite party name)"]
    S6 --> S7["7. Speak & Display Statutory Verdict\n(Badge with colour, icon, text, and verified rule IDs)"]
    S7 --> S8["8. Generate Statutory Document Pack\n(PDF via fpdf2 + Printable HTML View)"]
```

### The Five Verdicts

| Verdict Status | Badge & Icon | Meaning | Document Generated |
| :--- | :---: | :--- | :--- |
| **`BLOCKED`** | ⛔ Red | A mandatory prerequisite was skipped (e.g., no written Step-1 complaint to the bank/insurer, fewer than 30 days elapsed with no reply, or a court case is already pending). | Step-1 Formal Grievance Letter + Date-Stamped 30-Day Escalation Reminder |
| **`WRONG_FORUM`** | ⚠️ Orange | The user's desired forum lacks pecuniary or statutory jurisdiction (e.g., asking for State Commission when consideration paid is Rs 65,000, or an insurance claim exceeding the Ombudsman ceiling). | Complaint Pack routed to the legally correct forum (`District` / `State` / `National Commission` or `Ombudsman`) |
| **`TOO_LATE`** | ⌛ Purple | The statutory limitation window has expired (2 years from cause of action for consumer cases; 1 year from reply or 1 year + 30 days without reply for ombudsman cases). | Pre-Litigation Legal Notice + Section 69(2) Condonation of Delay Guidance |
| **`NEED_INFO`** | ❓ Blue | No blocking rule has fired yet, and a required fact is missing. Asks **one** spoken follow-up question of 12 words or fewer. | Awaits user answer (or drafts interim template with placeholders) |
| **`READY`** | ✅ Green | All prerequisites, pecuniary thresholds, and limitation windows are satisfied. Prompts spoken read-back confirmation of high-stakes fields. | Full RBI / Insurance Ombudsman Draft or Consumer Commission Complaint + Legal Notice + Evidence Checklist |

#### Verdict Screenshots

| `BLOCKED` Verdict (`RBI-PRE-01`) | `WRONG_FORUM` Verdict (`CPA-JUR-01`) | `READY` Verdict (`INS-PRE-01..04`) |
| :---: | :---: | :---: |
| ![Blocked Verdict](docs/screenshots/blocked_verdict.png) | ![Wrong Forum Verdict](docs/screenshots/wrong_forum_verdict.png) | ![Ready Verdict](docs/screenshots/ready_verdict.png) |

---

## Try It in 60 Seconds

**No API keys and no `.env` file are needed.** The entire application runs inside a single container in deterministic local mode.

```bash
git clone https://github.com/Rithwik-Ravi/shikayatsetu.git
cd shikayatsetu
docker compose up --build
```

1. Open **[http://localhost:3000](http://localhost:3000)** in your browser.
2. Click any of the four **"Try without a microphone (One-Click Demo Scenarios)"** buttons — or press **"Press to Speak"** to use your microphone.
3. Review the **Extracted Facts**, **Statutory Verdict**, and **Next Step & Document** cards, then click **"Download Pre-Flight PDF Document"** or **"Open Printable HTML View"**.

---

## Why You Can Trust the Verdicts

- **Rules as Data:** Every threshold, waiting period, and limitation rule is stored declaratively in [`rules/rules.yaml`](rules/rules.yaml) and loaded at startup.
- **Every Verdict Cites Rule IDs:** No verdict is ever shown without the exact rule ID (`CPA-JUR-01`, `RBI-PRE-01`, etc.), full rule text, verification date, and official link.
- **The LLM Never Decides:** All evaluations happen in pure deterministic Python functions in [`app/engine.py`](app/engine.py). Even if an optional cloud API key is configured, [`app/llm_adapter.py`](app/llm_adapter.py) is restricted strictly to slot extraction and never touches verdict logic.

### Statutory Rules Table (`rules/rules.yaml`)

| Rule ID | Domain | Summary of Statutory Rule | Official Source URL | Verified | Verified On |
| :--- | :---: | :--- | :--- | :---: | :---: |
| `CPA-LIM-01` | `consumer` | Consumer complaint within **2 years** from the date on which the cause of action arises (Section 69, Consumer Protection Act, 2019). | [Consumer Affairs CP Act 2019 PDF](https://consumeraffairs.gov.in/public/upload/files/CP%20Act%202019_1732700731.pdf) | `true` | `2026-11-29` |
| `CPA-JUR-01` | `consumer` | Forum set strictly by **consideration paid** (not compensation claimed): District up to Rs 50 lakh; State above Rs 50 lakh up to Rs 2 crore; National above Rs 2 crore (2021 Jurisdiction Rules). | [Consumer Affairs 2021 Rules Gazette PDF](https://consumeraffairs.gov.in/public/upload/files/232278_1732705181.pdf) | `true` | `2026-11-29` |
| `RBI-PRE-01` | `bank` | Written complaint to the Regulated Entity (bank/NBFC/payment issuer) first; escalate to RBI Ombudsman after **30 days** with no reply, or on an unsatisfactory reply. | [RBI Press Release PRID 52549](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=52549) | `true` | `2026-11-29` |
| `RBI-LIM-01` | `bank` | Under RB-IOS 2021, file within **1 year** of the entity's reply, or **1 year and 30 days** from the complaint if no reply (Note: RBI's RB-IOS 2026 FAQ update tightens post-July 2026 filings to 90 days from timeline expiry/last communication). | [RBI RB-IOS 2021 Official PDF](https://rbidocs.rbi.org.in/rdocs/Content/PDFs/RBIOS2021_121121.pdf) | `true` | `2026-11-29` |
| `RBI-COURT-01` | `bank` | Not maintainable if the same grievance is pending before, or settled/decided on merits by, any Court, Tribunal, Arbitrator, or other judicial/quasi-judicial forum. | [RBI Ombudsman Official FAQ 3407](https://www.rbi.org.in/commonperson/English/Scripts/FAQs.aspx?Id=3407) | `true` | `2026-11-29` |
| `INS-PRE-01` | `insurance` | Written complaint/representation to the insurer first; escalate after **1 month (30 days)** with no reply or upon rejection/unsatisfactory reply. | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |
| `INS-LIM-01` | `insurance` | File within **1 year** of the insurer's rejection/final reply (or within 1 year after the 1-month reply window expires). | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |
| `INS-VAL-01` | `insurance` | Claim/compensation value within the Insurance Ombudsman ceiling (**Rs 50 lakh** on official CIO FAQ Q9 & Q11; configurable via `INSURANCE_OMBUDSMAN_CEILING`, originally Rs 30 lakh under unamended Rule 17(3)). | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |
| `INS-COURT-01` | `insurance` | Not pending before or disposed of by any Court, Consumer Forum/Commission, or Arbitrator. | [Council for Insurance Ombudsmen FAQs](https://www.cioins.co.in/Faqs) | `true` | `2026-11-29` |

---

## Messy Speech Handling

Real complainants self-correct mid-sentence (`"nahi nahi"`, `"matlab"`, `"sorry"`, `"actually"`, `"ruko"`, `"नहीं नहीं"`). ShikayatSetu's deterministic parser (`app/extract.py`) resolves Indian number words (`hazaar`, `lakh`, `crore`, `dedh`, `dhai`, `saadhe teen lakh`), applies the **last value wins** rule per slot, separates consideration paid from compensation claimed, and preserves an explicit audit trail of what was corrected:

**Spoken Input (Before):**
```text
"Maine Voltas ka AC 62 hazaar... nahi nahi, 65 hazaar mein pichle mahine kharida tha,
 woh kharab nikla aur mujhe 60 lakh compensation ke liye State Commission jaana hai."
```

**Extracted State & Audit Trail (After, with `today="2026-11-29"`):**
```json
{
  "domain": "consumer",
  "party_name": "Voltas Limited",
  "amount_paid": 65000.0,
  "amount_claimed": 6000000.0,
  "event_date": "2026-10-29",
  "desired_forum": "State Commission",
  "confidence": {
    "domain": "high",
    "party_name": "high",
    "amount_paid": "medium",
    "amount_claimed": "medium",
    "event_date": "medium",
    "desired_forum": "high"
  },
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
Because `CPA-JUR-01` sets pecuniary jurisdiction by **consideration paid (`Rs 65,000`)** rather than compensation claimed (`Rs 60,00,000`), the engine deterministically returns `WRONG_FORUM` and redirects the complainant from `State Commission` to `District Commission`.

---

## Evaluation

The 30 end-to-end cases in [`eval/cases.jsonl`](eval/cases.jsonl) were written by the team to test realistic single-turn and multi-turn utterances in Hindi (Devanagari), English, and Hinglish (Roman). **This is a deterministic regression suite, not a field-accuracy claim on live wildlife audio.**

- **Dev / Test Split Discipline:** The 30 cases are split evenly into `15 dev` and `15 test` cases. Extractor rules were tuned strictly on `dev` (reaching `15/15`). Once frozen, the `test` split was run once without retuning (`14/15` on `test`, `29/30` / `96.7%` overall).
- **Analysis of the 1 Held-Out Test Failure (`TEST-10`):** In `TEST-10` (*"Maine pichle mahine Amazon se ek washing machine kharidi jo kharab nikli"*), the Hindi word `"ek"` was used as an indefinite article (*"a washing machine"*) rather than a currency amount, which the un-tuned number parser interpreted as `1.0` instead of leaving `amount_paid` empty (`NEED_INFO`). In accordance with our evaluation protocol, we froze the code before running `test` and report the exact unmodified output of [`eval/results.md`](eval/results.md) below:

### Verbatim Output of `eval/results.md`

| Split | Cases | Status Accuracy | Forum Accuracy | Joint Exact Match |
| :--- | :---: | :---: | :---: | :---: |
| **dev** | 15 | 15/15 (100.0%) | 15/15 (100.0%) | **15/15 (100.0%)** |
| **test** | 15 | 14/15 (93.3%) | 14/15 (93.3%) | **14/15 (93.3%)** |
| **Overall** | **30** | **29/30 (96.7%)** | **29/30 (96.7%)** | **29/30 (96.7%)** |

<details>
<summary><strong>Click to expand full 30-case table from <code>eval/results.md</code></strong></summary>

| ID | Split | Description | Expected Status | Actual Status | Expected Forum | Actual Forum | Result |
| :--- | :---: | :--- | :---: | :---: | :--- | :--- | :---: |
| `DEV-01` | `dev` | Bank UPI debit with no prior complaint to bank | `BLOCKED` | `BLOCKED` | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | **PASS** |
| `DEV-02` | `dev` | Consumer AC refund with self-correction (62k -> 65k) and wrong forum wish (State Commission for 60L) | `WRONG_FORUM` | `WRONG_FORUM` | District Commission | District Commission | **PASS** |
| `DEV-03` | `dev` | Insurance claim rejected >30 days ago with insurer already written to | `READY` | `READY` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `DEV-04` | `dev` | Consumer fridge bought 3 years ago (older than 2-year limitation) | `TOO_LATE` | `TOO_LATE` | District Commission | District Commission | **PASS** |
| `DEV-05` | `dev` | Multi-turn bank escalation after 40 days with no reply | `READY` | `READY` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-06` | `dev` | Bank complaint filed only 15 days ago with no reply yet | `BLOCKED` | `BLOCKED` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-07` | `dev` | Bank complaint where court case is already pending | `BLOCKED` | `BLOCKED` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-08` | `dev` | Bank complaint older than 1 year after rejection | `TOO_LATE` | `TOO_LATE` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-09` | `dev` | Insurance claim with no prior complaint to insurer | `BLOCKED` | `BLOCKED` | Insurer Grievance Redressal Officer (Step-1 Mandatory before Insurance Ombudsman) | Insurer Grievance Redressal Officer (Step-1 Mandatory before Insurance Ombudsman) | **PASS** |
| `DEV-10` | `dev` | Insurance claim exceeding Ombudsman ceiling (65 lakh -> State Commission) | `WRONG_FORUM` | `WRONG_FORUM` | State Commission | State Commission | **PASS** |
| `DEV-11` | `dev` | Multi-turn consumer laptop purchase in March with self-correction via matlab | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `DEV-12` | `dev` | Consumer flat purchase of 75 lakh (State Commission pecuniary jurisdiction) | `READY` | `READY` | State Commission | State Commission | **PASS** |
| `DEV-13` | `dev` | Consumer luxury apartment purchase of 2.5 crore (National Commission jurisdiction) | `READY` | `READY` | National Commission | National Commission | **PASS** |
| `DEV-14` | `dev` | Devanagari consumer complaint with missing event date (NEED_INFO) | `NEED_INFO` | `NEED_INFO` | District Commission | District Commission | **PASS** |
| `DEV-15` | `dev` | Insurance complaint filed 10 days ago with no reply yet | `BLOCKED` | `BLOCKED` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-01` | `test` | Devanagari bank UPI complaint without prior complaint | `BLOCKED` | `BLOCKED` | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | **PASS** |
| `TEST-02` | `test` | Bank complaint with sorry self-correction and >30 days wait | `READY` | `READY` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `TEST-03` | `test` | Bank complaint with unsatisfactory reply within 20 days | `READY` | `READY` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `TEST-04` | `test` | Multi-turn insurance complaint ending in READY | `READY` | `READY` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-05` | `test` | Insurance complaint pending in consumer court | `BLOCKED` | `BLOCKED` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-06` | `test` | Insurance claim rejected 2 years ago (expired 1-year limitation) | `TOO_LATE` | `TOO_LATE` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-07` | `test` | Consumer complaint with ruko self-correction and readback confirmation | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `TEST-08` | `test` | Consumer complaint with actually self-correction wanting National Commission for 80L consideration | `WRONG_FORUM` | `WRONG_FORUM` | State Commission | State Commission | **PASS** |
| `TEST-09` | `test` | Consumer complaint at exact 50 lakh boundary -> District Commission | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `TEST-10` | `test` | Consumer complaint missing amount_paid -> NEED_INFO | `NEED_INFO` | `READY` | Consumer Commission | District Commission | **FAIL** |
| `TEST-11` | `test` | Consumer complaint 3 years ago with self-correction -> TOO_LATE | `TOO_LATE` | `TOO_LATE` | District Commission | District Commission | **PASS** |
| `TEST-12` | `test` | Multi-turn bank complaint where user answers Nahi to prior_complaint -> BLOCKED | `BLOCKED` | `BLOCKED` | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | **PASS** |
| `TEST-13` | `test` | Insurance claim of 2.5 crore exceeding ceiling -> National Commission | `WRONG_FORUM` | `WRONG_FORUM` | National Commission | National Commission | **PASS** |
| `TEST-14` | `test` | Devanagari self-correction consumer complaint in March -> READY | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `TEST-15` | `test` | Consumer complaint wanting District Commission when consideration paid is 1.2 crore -> WRONG_FORUM | `WRONG_FORUM` | `WRONG_FORUM` | State Commission | State Commission | **PASS** |

</details>

---

## Architecture

```mermaid
flowchart LR
    subgraph Client["Plain HTML/CSS/JS Frontend (Offline-Ready)"]
        STT["Web Speech API\nSpeechRecognition & TTS"]
        DemoBtns["4 Sample Scenario\nButtons"]
        Cards["Facts • Verdict • Next Step\nCards + Print View"]
    end

    subgraph Backend["Single FastAPI Container (:3000)"]
        Router["app/main.py\nStateless REST Endpoints"]
        Extractor["app/extract.py\nDeterministic Parser"]
        Adapter["app/llm_adapter.py\nOptional LLM Slot Fallback"]
        Engine["app/engine.py\nPure Rules Engine"]
        RulesYAML["rules/rules.yaml\n9 Verified Statutory Rules"]
        PDFGen["app/docs.py\nfpdf2 PDF & HTML Generator"]
    end

    STT -->|POST /api/turn| Router
    DemoBtns -->|POST /api/turn| Router
    Router --> Extractor
    Extractor -.->|Only if optional key set| Adapter
    Extractor -->|ComplaintState| Engine
    RulesYAML --> Engine
    Engine -->|Verdict + Readback| Router
    Router --> Cards
    Cards -->|POST /api/document| PDFGen
```

A single FastAPI process (`app/main.py`) serves both the static vanilla HTML/CSS/JavaScript frontend (`web/`) and the stateless JSON/PDF API on port `3000`. There is no npm build step, no runtime CDN dependency, and no database: the complete `ComplaintState` round-trips between the client and `/api/turn`, ensuring zero server-side data retention. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for deep technical details.

---

## Voice Stack and Fallbacks

| Layer | Default (Zero Keys / Local) | Optional Upgrade | What Happens If It Fails |
| :--- | :--- | :--- | :--- |
| **Speech-to-Text (STT)** | Browser `SpeechRecognition` / `webkitSpeechRecognition` (`hi-IN`, `en-IN`, `ta-IN`, `te-IN`, `mr-IN`, `bn-IN`) | Cloud ASR via `SARVAM_API_KEY` | Friendly notice shown automatically (e.g., on Firefox); 4 one-click **"Try without a microphone"** buttons and keyboard fallback box remain 100% functional. |
| **Text-to-Speech (TTS)** | Browser `window.speechSynthesis` reading follow-ups, digit-grouped read-backs, and verdicts | Cloud Indic TTS | Silently degrades to on-screen `aria-live` transcript, read-back box, and high-contrast visual cards without throwing errors. |
| **Fact Extraction** | Deterministic regex & finite-state Indian number/date/correction parser (`app/extract.py`) | `app/llm_adapter.py` (`OPENAI_API_KEY`) for open-ended party/reference enrichment | Caught in `try/except` with 4s timeout; immediately returns the deterministic `ComplaintState` with zero downtime. |
| **Verdict & Rules Engine** | Pure Python evaluation (`app/engine.py`) of [`rules/rules.yaml`](rules/rules.yaml) | **None** (LLMs are barred by design from making verdicts) | Validated at startup and covered by deterministic boundary unit tests (`tests/test_engine.py`). |
| **Document Generation** | Local `fpdf2` PDF generation (`app/docs.py`) with bracketed placeholders `[Your full name]` | Printable HTML view (`format="html"`) with browser `window.print()` | Non-ASCII characters are sanitized to Latin-1 safe equivalents so PDF generation never fails on Devanagari inputs. |
| **Hosting & Runtime** | Single `python:3.12-slim` Docker container on port `3000` with Python `urllib` healthcheck | Cloud container deployment | Works completely offline on `localhost:3000` with no `.env` file. |

> **Privacy Note:** Browser speech recognition (`webkitSpeechRecognition`) may send audio to your browser vendor for transcription; this FastAPI server is completely stateless and stores nothing on disk or in any database. Clicking **"Delete everything"** wipes all client-side state immediately.

---

## Optional Keys

ShikayatSetu requires **no keys** to boot, extract facts, evaluate rules, or generate PDFs. If you copy `.env.example` to `.env` (or pass environment variables), the following optional settings are supported:

- `SARVAM_API_KEY`: Optional placeholder for cloud Indic speech integration (`GET /api/status` reports whether keys are present or running in `local` mode).
- `OPENAI_API_KEY`: Optional key used only by `app/llm_adapter.py` to fill unextracted `party_name` or `reference_no` fields if `use_cloud=True` is enabled; never affects verdict logic.
- `INSURANCE_OMBUDSMAN_CEILING`: Configurable Insurance Ombudsman claim ceiling in INR. Defaults to `5000000` (Rs 50 lakh, per the verified official Council for Insurance Ombudsmen FAQ). Set to `3000000` to test against the original unamended 2017 Rule 17(3) ceiling.
- `PORT`: HTTP listening port (defaults to `3000`).

---

## Running Tests and Eval

```bash
# 1. Install pinned dependencies
pip install -r requirements.txt

# 2. Run the 79 unit and integration tests (extractor, engine boundaries, docs, API)
pytest -v

# 3. Run the 30-case evaluation suite (regenerates eval/results.md)
python eval/run_eval.py

# 4. Run only the dev split
python eval/run_eval.py --split dev
```

---

## Limitations (Honest) and Roadmap

### Current Known Limitations
1. **Extraction Language Coverage:** While the browser STT/TTS selector supports Tamil (`ta-IN`), Telugu (`te-IN`), Marathi (`mr-IN`), and Bengali (`bn-IN`), the deterministic fact extractor (`app/extract.py`) currently parses **Hindi, English, and Hinglish** (Roman and Devanagari).
2. **Indefinite Article vs. Number Ambiguity (`"ek"`):** As exposed by held-out test case `TEST-10`, the Hindi word `"ek"` used as an indefinite article (*"ek washing machine"*) can be parsed as the number `1` when no currency amount is present in the utterance.
3. **Domain Coverage:** Rules currently cover Banking/UPI (`RB-IOS`), Personal Insurance (`Insurance Ombudsman Rules, 2017`), and Goods/Services Consumer Disputes (`Consumer Protection Act, 2019`), and do not yet cover RERA, Telecom (TRAI/TCCMS), or Securities (SEBI SCORES).

### Roadmap
- **Regional Extraction Lexicons:** Add deterministic number, date, and negation grammars for Tamil, Telugu, Marathi, and Bengali.
- **WhatsApp Voice-Note Bot:** Allow citizens to forward a WhatsApp voice note and receive a spoken pre-flight verdict + PDF draft in reply.
- **Lawyer-Reviewed Rule Packs:** Expand `rules/rules.yaml` with lawyer-audited rule sets for RERA real-estate delays, aviation (AirSewa), and SEBI SCORES.
- **Field Pilots:** Partner with Common Service Centres (CSCs), law school legal-aid clinics, and district consumer societies for assisted voice-filing pilots.

---

## Disclaimer, Licence, and Credits

- **Disclaimer:** **Guidance only, not legal advice.** ShikayatSetu is an educational and procedural pre-flight tool. Always verify limitation dates and jurisdiction facts with a qualified legal practitioner or legal-aid clinic before filing formal proceedings.
- **Licence:** Released under the [MIT License](LICENSE).
- **Credits:** Built for the Scaler x Wispr Flow *"India Runs on Voice"* Hackathon (Round 2). Statutory rules verified against official publications of the Ministry of Consumer Affairs (`consumeraffairs.gov.in`), Reserve Bank of India (`rbi.org.in`), and Council for Insurance Ombudsmen (`cioins.co.in`).

<!-- TODO: keep only if true -->
*Built with Wispr Flow*
