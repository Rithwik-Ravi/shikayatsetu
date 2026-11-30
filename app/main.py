"""FastAPI server for ShikayatSetu serving both the stateless API and plain-JS frontend."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from app.config import APP_VERSION, RULES_BY_ID, WEB_DIR, get_status_info
from app.docs import generate_document_html, generate_document_pdf
from app.engine import determine_turn_outcome
from app.extract import build_facts_list
from app.llm_adapter import extract_with_optional_llm
from app.models import ComplaintState, DocumentRequest, TurnRequest, TurnResponse

app = FastAPI(
    title="ShikayatSetu — Voice-First Complaint Pre-Flight for India",
    description="Deterministic statutory grievance pre-flight for Banking, Insurance, and Consumer disputes.",
    version=APP_VERSION,
)

SAMPLE_UTTERANCES: List[Dict[str, Any]] = [
    {
        "id": "bank_blocked",
        "title": "1. Bank UPI Debit (No Prior Complaint)",
        "badge": "Bank • Step-1 Check",
        "lang": "hi-IN",
        "transcript": (
            "Mere SBI account se kal 25 hazaar rupaye UPI se kat gaye, "
            "maine abhi tak bank mein koi complaint nahi ki hai."
        ),
        "expected_status": "BLOCKED",
    },
    {
        "id": "consumer_wrong_forum",
        "title": "2. AC Refund (62k → 65k Correction + 60L State Commission)",
        "badge": "Consumer • Self-Correction & Forum",
        "lang": "hi-IN",
        "transcript": (
            "Maine Voltas ka AC 62 hazaar... nahi nahi, 65 hazaar mein pichle mahine kharida tha, "
            "woh kharab nikla aur mujhe 60 lakh compensation ke liye State Commission jaana hai."
        ),
        "expected_status": "WRONG_FORUM",
    },
    {
        "id": "insurance_ready",
        "title": "3. Insurance Claim Rejected (>30 Days Ago, Insurer Written To)",
        "badge": "Insurance • Escalation Ready",
        "lang": "en-IN",
        "transcript": (
            "Star Health rejected my mediclaim of 5 lakh rupees. I already sent a written complaint "
            "to the insurer 45 days ago and they rejected my representation. No court case is pending."
        ),
        "expected_status": "READY",
    },
    {
        "id": "consumer_too_late",
        "title": "4. Consumer Case (>2 Years Old)",
        "badge": "Consumer • Limitation Check",
        "lang": "hi-IN",
        "transcript": (
            "Maine teen saal pehle Samsung ka fridge 45,000 mein kharida tha, "
            "tab se kharab pada hai aur company refund nahi de rahi."
        ),
        "expected_status": "TOO_LATE",
    },
]


@app.get("/api/status")
async def api_status() -> Dict[str, Any]:
    """Return runtime mode ('local'|'cloud'), missing optional keys, and app version."""
    return get_status_info()


@app.get("/api/samples")
async def api_samples() -> Dict[str, Any]:
    """Return the sample utterances used by the 'Try without a microphone' buttons."""
    return {"samples": SAMPLE_UTTERANCES}


@app.get("/api/rules")
async def api_rules() -> Dict[str, Any]:
    """Return all statutory rules loaded from rules/rules.yaml."""
    return {"rules": list(RULES_BY_ID.values())}


@app.post("/api/turn", response_model=TurnResponse)
async def api_turn(req: TurnRequest) -> TurnResponse:
    """Stateless turn handler: extract facts, run deterministic rules, return verdict & follow-up/readback."""
    current_state = req.state if req.state is not None else ComplaintState()
    if req.transcript and req.transcript.strip():
        current_state = extract_with_optional_llm(
            current_state,
            req.transcript,
            today_str=req.today,
            use_cloud=False,
        )

    updated_state, verdict, next_question, readback, phase = determine_turn_outcome(
        current_state,
        lang=req.lang or "hi-IN",
        today_str=req.today,
    )
    facts = build_facts_list(updated_state)
    return TurnResponse(
        state=updated_state,
        facts=facts,
        verdict=verdict,
        next_question=next_question,
        readback=readback,
        phase=phase,
    )


@app.post("/api/document")
async def api_document(req: DocumentRequest) -> Response:
    """Generate and return a PDF (application/pdf) or HTML print view for the complaint state."""
    if req.format == "html":
        html_content = generate_document_html(req.state, today_str=req.today)
        return HTMLResponse(content=html_content)

    pdf_bytes = generate_document_pdf(req.state, today_str=req.today)
    filename = f"shikayatsetu_{req.state.domain}_preflight.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/", response_class=HTMLResponse)
async def serve_index() -> HTMLResponse:
    """Serve the real main application screen at /."""
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="web/index.html not found")
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))


@app.get("/fonts/{font_name}")
async def serve_font_asset(font_name: str) -> Response:
    """Serve self-hosted OFL WOFF2 font files from web/fonts/."""
    fonts_dir = WEB_DIR / "fonts"
    font_path = (fonts_dir / font_name).resolve()
    if not str(font_path).startswith(str(fonts_dir.resolve())) or not font_path.exists():
        raise HTTPException(status_code=404, detail="Font not found")
    return Response(content=font_path.read_bytes(), media_type="font/woff2")


@app.get("/{asset_name}")
async def serve_web_asset(asset_name: str) -> Response:
    """Serve static frontend assets (app.js, style.css, tokens.css, voice.js) without a build step."""
    allowed = {
        "app.js": "application/javascript",
        "voice.js": "application/javascript",
        "style.css": "text/css",
        "tokens.css": "text/css",
    }
    if asset_name in allowed:
        asset_path = WEB_DIR / asset_name
        if asset_path.exists():
            return Response(content=asset_path.read_text(encoding="utf-8"), media_type=allowed[asset_name])
    raise HTTPException(status_code=404, detail="Not found")


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
