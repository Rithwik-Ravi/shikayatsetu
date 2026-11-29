# ShikayatSetu Architecture (`docs/ARCHITECTURE.md`)

## 1. Design Philosophy: Deterministic Pre-Flight, Zero LLM Decision-Making

ShikayatSetu enforces a strict architectural boundary between **fact extraction** and **statutory decision-making**:

1. **The LLM never decides anything.** All forum selection, prerequisite checks, and limitation calculations are executed by pure deterministic functions in `app/engine.py` reading `rules/rules.yaml`.
2. **Offline-first & zero-key boot.** Both the default speech/text extractor (`app/extract.py`) and the rules engine (`app/engine.py`) run locally with zero external API keys and zero network dependencies.
3. **Stateless server contract.** The FastAPI server stores no database or session state; the full `ComplaintState` travels in the JSON request/response of `POST /api/turn` and can be cleared instantly with the **"Delete everything"** button.

---

## 2. Component Diagram

```mermaid
flowchart LR
    subgraph Browser["Browser Front End (Plain HTML/CSS/JS)"]
        Mic["Web Speech API\n(SpeechRecognition / TTS)"]
        Samples["4 One-Click Demo\nSample Buttons"]
        UI["3 Cards UI:\nFacts • Verdict • Next Step"]
    end

    subgraph Container["Single Docker Container (FastAPI on :3000)"]
        API["app/main.py\n(/api/turn, /api/document, /api/status)"]
        Extract["app/extract.py\nDeterministic Hindi/English/Hinglish Parser"]
        LLMAdapter["app/llm_adapter.py\nOptional Cloud Fallback (Extract Only)"]
        Engine["app/engine.py\nPure Deterministic Rules Engine"]
        Rules["rules/rules.yaml\nVerified Statutory Rules Data"]
        Docs["app/docs.py\nfpdf2 PDF + HTML Print Generator"]
    end

    Mic -->|Transcript + State| API
    Samples -->|Transcript + State| API
    API --> Extract
    Extract -.->|Optional if key set| LLMAdapter
    Extract -->|ComplaintState + Confidence| Engine
    Rules -->|Loaded at startup| Engine
    Engine -->|Verdict + Follow-Up / Readback| API
    API -->|TurnResponse JSON| UI
    UI -->|POST /api/document| Docs
    Docs -->|PDF Bytes / Printable HTML| UI
```

---

## 3. Data Flow Across a Turn (`POST /api/turn`)

1. **Input normalization (`app/extract.py`)**:
   - Converts Devanagari digits (`०-९`) to ASCII (`0-9`).
   - Masks explicit dates (`12/03/2026`, `2026-03-12`) and relative time spans (`40 din pehle`, `teen saal pehle`) before tokenizing currency expressions so date numbers never collide with monetary amounts.
2. **Slot-targeted extraction (`state.awaiting`)**:
   - When the previous turn asked a follow-up question for a specific missing slot (e.g., `awaiting="prior_complaint"` or `awaiting="event_date"`), the extractor parses the user's answer for that slot first.
3. **Spoken self-correction resolution**:
   - Detects correction markers (`"nahi nahi"`, `"matlab"`, `"sorry"`, `"actually"`, `"ruko"`, `"नहीं नहीं"`).
   - Applies the **last value wins** rule while recording a `CorrectionRecord` (`slot`, `previous_value`, `corrected_value`, `marker`) so the UI displays a transparent strike-through audit trail.
4. **Deterministic rules evaluation (`app/engine.py`)**:
   - Evaluates the populated `ComplaintState` against `rules/rules.yaml`.
   - Returns a blocking verdict (`BLOCKED`, `WRONG_FORUM`, `TOO_LATE`) as soon as any disqualifying or redirecting fact is known, even if other slots are still empty.
   - Otherwise returns `NEED_INFO` with a single spoken follow-up question (`<= 12 words`) in the user's language (`hi-IN` or `en-IN`), or `READY`.
5. **High-stakes read-back confirmation**:
   - Before finalizing a `READY` state, `phase` transitions to `"confirm"` and returns a spoken read-back grouping digits into words (`"sixty-five thousand rupees"`) for `amount_paid` / `claim_amount`, `party_name`, `event_date`, and `prior_complaint_date`.
6. **Statutory document generation (`app/docs.py`)**:
   - Generates either (a) a Step-1 grievance letter with a date-stamped 30-day reminder, (b) an RBI/Insurance Ombudsman complaint draft, or (c) a Consumer Commission complaint draft + pre-litigation legal notice + e-Daakhil evidence checklist.
