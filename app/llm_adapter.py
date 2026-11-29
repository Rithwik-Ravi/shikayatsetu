"""Optional LLM extractor adapter with graceful deterministic fallback.

Non-negotiable principle: The LLM never decides any verdict.
Even when an optional API key is configured, the adapter may ONLY extract slot fields
into the exact same ComplaintState schema and always falls back cleanly to the
deterministic extractor (`app.extract.extract_turn`) if keys are missing, network
is unavailable, or any error occurs.
"""

from __future__ import annotations

import json
from typing import Optional

import httpx

from app.config import get_api_keys
from app.extract import extract_turn
from app.models import ComplaintState


def extract_with_optional_llm(
    state: Optional[ComplaintState],
    transcript: str,
    today_str: Optional[str] = None,
    use_cloud: bool = False,
) -> ComplaintState:
    """Run deterministic extractor first; optionally enrich missing fields via cloud LLM if enabled.

    Never raises on missing keys or network errors.
    """
    deterministic_state = extract_turn(state, transcript, today_str=today_str)
    keys = get_api_keys()

    if not use_cloud or not keys:
        return deterministic_state

    openai_key = keys.get("OPENAI_API_KEY")
    if not openai_key:
        return deterministic_state

    try:
        prompt = (
            "Extract complaint facts as strict JSON matching keys: "
            "domain (bank|insurance|consumer|unknown), amount_paid (number|null), "
            "amount_claimed (number|null), claim_amount (number|null), "
            "event_date (YYYY-MM-DD|null), prior_complaint (bool|null), "
            "prior_complaint_date (YYYY-MM-DD|null), "
            "reply_status (none|unsatisfactory|satisfactory|null), "
            "party_name (string|null), court_case_pending (bool|null), "
            "desired_forum (string|null). Do not make legal decisions.\n"
            f"Today: {today_str or ''}\nTranscript: {transcript}"
        )
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {openai_key}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.0,
            },
            timeout=4.0,
        )
        if resp.status_code == 200:
            payload = resp.json()
            content = payload["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            for slot in (
                "party_name",
                "reference_no",
                "desired_forum",
            ):
                if getattr(deterministic_state, slot) is None and parsed.get(slot):
                    setattr(deterministic_state, slot, parsed[slot])
                    deterministic_state.confidence[slot] = "medium"
    except Exception:
        # Always degrade gracefully to deterministic extraction
        return deterministic_state

    return deterministic_state
