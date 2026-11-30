"""Deterministic rules engine for ShikayatSetu.

All verdicts come strictly from pure deterministic code evaluating `rules/rules.yaml`.
The LLM never makes or influences any decision here.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

from app.config import (
    CPA_DISTRICT_MAX,
    CPA_LIMITATION_YEARS,
    CPA_STATE_MAX,
    OMBUDSMAN_LIMITATION_YEARS,
    OMBUDSMAN_WAIT_DAYS,
    RBI_LIMITATION_DAYS,
    RULES_BY_ID,
    get_insurance_ceiling,
)
from app.extract import format_inr, number_to_speech_words, resolve_today
from app.models import ComplaintState, PhaseType, RuleReason, Verdict


def add_years(d: date, years: int) -> date:
    """Add exact calendar years to a date, clamping Feb 29 to Feb 28 on non-leap years."""
    target_year = d.year + years
    max_day = calendar.monthrange(target_year, d.month)[1]
    return date(target_year, d.month, min(d.day, max_day))


def parse_iso_date(date_str: Optional[str]) -> Optional[date]:
    """Parse an ISO YYYY-MM-DD date string safely."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def get_rule_reason(rule_id: str, custom_note: Optional[str] = None) -> RuleReason:
    """Look up a rule from rules/rules.yaml and return a RuleReason object."""
    rule = RULES_BY_ID.get(rule_id, {})
    base_text = rule.get("text", f"Rule {rule_id}")
    text = f"{base_text} ({custom_note})" if custom_note else base_text
    return RuleReason(
        rule_id=rule_id,
        text=text,
        source_url=rule.get("source_url"),
        verified=rule.get("verified"),
        verified_on=rule.get("verified_on"),
    )


def consumer_forum_for_amount(amount_paid: float) -> str:
    """Determine consumer commission under CPA-JUR-01 by consideration paid."""
    if amount_paid <= CPA_DISTRICT_MAX:
        return "District Commission"
    if amount_paid <= CPA_STATE_MAX:
        return "State Commission"
    return "National Commission"


def follow_up_question_for_slot(slot: str, lang: str = "hi-IN") -> str:
    """Return ONE short spoken follow-up question (<= 12 words) in the user's language."""
    is_english = lang.lower().startswith("en")

    questions_en: Dict[str, str] = {
        "domain": "Is your complaint about a bank, insurance, or consumer purchase?",
        "prior_complaint": "Did you already send a written complaint to them first?",
        "prior_complaint_date": "On what date did you send that written complaint?",
        "reply_status": "Did they reply or reject your complaint?",
        "amount_paid": "How much money did you pay or lose?",
        "claim_amount": "What is your total insurance claim amount in rupees?",
        "event_date": "On what date did this purchase or incident happen?",
        "party_name": "Which bank, insurer, or company is this complaint against?",
        "court_case_pending": "Is any court case already pending on this matter?",
    }

    questions_hi: Dict[str, str] = {
        "domain": "Kya aapki shikayat bank, insurance, ya consumer kharidari ki hai?",
        "prior_complaint": "Kya aapne pehle company ya bank ko likhit shikayat bheji?",
        "prior_complaint_date": "Aapne woh likhit shikayat kis tarikh ko bheji thi?",
        "reply_status": "Kya unka koi jawab aaya ya shikayat reject hui?",
        "amount_paid": "Aapne kul kitne rupaye ka bhugtan kiya tha?",
        "claim_amount": "Aapka insurance claim kul kitne rupaye ka hai?",
        "event_date": "Yeh kharidari ya ghatna kis tarikh ko hui thi?",
        "party_name": "Yeh shikayat kis bank ya company ke khilaf hai?",
        "court_case_pending": "Kya is maamle par koi court case chal raha hai?",
    }

    table = questions_en if is_english else questions_hi
    q = table.get(slot, "Could you share the missing detail?" if is_english else "Kripya bachi hui jaankari batayein?")
    # Enforce <= 12 words invariant
    words = q.split()
    if len(words) > 12:
        q = " ".join(words[:12])
    return q


def build_readback_speech(state: ComplaintState, lang: str = "hi-IN") -> Optional[str]:
    """Build spoken read-back for high-stakes or low-confidence fields before final confirmation.

    High-stakes fields per spec: amount_paid (or claim_amount), event_date, party_name, prior_complaint_date.
    Digits are grouped into spoken words (e.g. 'sixty-five thousand rupees').
    """
    parts: List[str] = []
    amount_val = state.claim_amount if (state.domain == "insurance" and state.claim_amount is not None) else state.amount_paid
    if amount_val is not None:
        spoken_amt = number_to_speech_words(amount_val, lang=lang)
        parts.append(f"Amount: {spoken_amt} ({format_inr(amount_val)})")

    if state.party_name:
        parts.append(f"Party: {state.party_name}")

    if state.event_date:
        parts.append(f"Event date: {state.event_date}")

    if state.prior_complaint_date and state.prior_complaint_date != state.event_date:
        parts.append(f"Prior complaint date: {state.prior_complaint_date}")

    # Include any other low/medium confidence slot
    for slot, conf in state.confidence.items():
        if conf == "low" and slot not in {"amount_paid", "claim_amount", "party_name", "event_date", "prior_complaint_date"}:
            val = getattr(state, slot, None)
            if val is not None:
                parts.append(f"{slot}: {val}")

    if not parts:
        return None

    summary = "; ".join(parts)
    if lang.lower().startswith("en"):
        return f"Please confirm key details — {summary}. Say Yes or Haan to confirm, or speak a correction."
    return f"Kripya mukhya jaankari confirm karein — {summary}. Sahi hai toh Haan bolein, ya sudhaar bolein."


def evaluate_state(
    state: ComplaintState,
    today_str: Optional[str] = None,
    insurance_ceiling: Optional[int] = None,
) -> Verdict:
    """Pure deterministic rules evaluation returning Verdict."""
    today = resolve_today(today_str)
    ceiling = insurance_ceiling if insurance_ceiling is not None else get_insurance_ceiling()

    if state.domain == "unknown":
        return Verdict(
            status="NEED_INFO",
            forum="To be determined",
            reasons=[],
            missing=["domain"],
            next=["Specify whether your complaint is against a bank, an insurer, or a seller/service provider."],
        )

    if state.domain == "bank":
        return _evaluate_bank(state, today)

    if state.domain == "insurance":
        return _evaluate_insurance(state, today, ceiling)

    return _evaluate_consumer(state, today)


def _evaluate_bank(state: ComplaintState, today: date) -> Verdict:
    """Evaluate bank/UPI/NBFC complaints against RBI-PRE-01, RBI-LIM-01, RBI-COURT-01."""
    forum = "RBI Ombudsman"

    # Blocking check 1: Court or other forum case pending
    if state.court_case_pending is True:
        return Verdict(
            status="BLOCKED",
            forum=forum,
            reasons=[get_rule_reason("RBI-COURT-01")],
            missing=[],
            next=[
                "Your matter is already pending or decided before a court/forum, so the RBI Ombudsman cannot entertain it.",
                "Pursue your relief in the forum where proceedings are currently active.",
            ],
        )

    # Blocking check 2: Did the user complain to the Regulated Entity first?
    if state.prior_complaint is False:
        return Verdict(
            status="BLOCKED",
            forum="Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman)",
            reasons=[get_rule_reason("RBI-PRE-01")],
            missing=[],
            next=[
                "Download and send the generated Step-1 written grievance letter to your bank/regulated entity first.",
                "Keep a dated acknowledgement; escalate to the RBI Ombudsman if no reply arrives within 30 days or if the reply is unsatisfactory.",
            ],
            earliest_filing_date=(today + timedelta(days=OMBUDSMAN_WAIT_DAYS)).isoformat(),
        )

    if state.prior_complaint is None:
        return Verdict(
            status="NEED_INFO",
            forum=forum,
            reasons=[get_rule_reason("RBI-PRE-01")],
            missing=["prior_complaint"],
            next=["Confirm whether you have already filed a written complaint with the bank."],
        )

    # prior_complaint is True: check complaint date
    comp_date_str = state.prior_complaint_date or state.event_date
    comp_date = parse_iso_date(comp_date_str)
    if comp_date is None:
        return Verdict(
            status="NEED_INFO",
            forum=forum,
            reasons=[get_rule_reason("RBI-PRE-01"), get_rule_reason("RBI-LIM-01")],
            missing=["prior_complaint_date"],
            next=["Provide the date on which you submitted your written complaint to the bank."],
        )

    elapsed_days = (today - comp_date).days
    earliest_date = (comp_date + timedelta(days=OMBUDSMAN_WAIT_DAYS)).isoformat()

    # If fewer than 30 days elapsed and no unsatisfactory reply yet -> BLOCKED
    if elapsed_days < OMBUDSMAN_WAIT_DAYS and state.reply_status != "unsatisfactory":
        return Verdict(
            status="BLOCKED",
            forum=forum,
            reasons=[
                get_rule_reason(
                    "RBI-PRE-01",
                    f"Only {max(0, elapsed_days)} days elapsed since complaint on {comp_date.isoformat()}; 30-day wait ends on {earliest_date}",
                )
            ],
            missing=[],
            next=[
                f"Wait until {earliest_date} (30 days from your Step-1 complaint) before filing with the RBI Ombudsman, unless you receive an unsatisfactory reply earlier.",
                "Use the Step-1 reminder letter to follow up with the bank in the meantime.",
            ],
            earliest_filing_date=earliest_date,
        )

    # Check limitation period under RB-IOS, 2026 (RBI-LIM-01):
    # 90 days from the Regulated Entity's last communication/reply, or 90 days after the 30-day reply window expires (120 days from complaint if no reply)
    if state.reply_status == "none":
        deadline = comp_date + timedelta(days=OMBUDSMAN_WAIT_DAYS + RBI_LIMITATION_DAYS)
    else:
        deadline = comp_date + timedelta(days=RBI_LIMITATION_DAYS)

    if today > deadline:
        return Verdict(
            status="TOO_LATE",
            forum=forum,
            reasons=[
                get_rule_reason(
                    "RBI-LIM-01",
                    f"RB-IOS 2026 90-day filing window expired on {deadline.isoformat()} based on complaint/reply date {comp_date.isoformat()}",
                )
            ],
            missing=[],
            next=[
                "The 90-day RBI Ombudsman escalation window under RB-IOS, 2026 has expired.",
                "Consider consulting a legal-aid clinic or filing before a Consumer Commission if you are still within the 2-year Consumer Protection Act limitation period.",
            ],
        )

    # Check if user asked for a non-ombudsman forum (e.g., State Commission for a standard bank ombudsman escalation)
    if state.desired_forum and state.desired_forum not in {"Ombudsman", "RBI Ombudsman"}:
        return Verdict(
            status="WRONG_FORUM",
            forum=forum,
            reasons=[get_rule_reason("RBI-PRE-01")],
            missing=[],
            next=[
                f"You mentioned {state.desired_forum}, but the cost-free statutory escalation forum for banking service deficiency is the {forum} (https://cms.rbi.org.in).",
                "Download the RBI Ombudsman complaint draft below.",
            ],
        )

    if state.amount_paid is None:
        return Verdict(
            status="NEED_INFO",
            forum=forum,
            reasons=[get_rule_reason("RBI-PRE-01")],
            missing=["amount_paid"],
            next=["Provide the disputed transaction or loss amount in rupees."],
        )

    return Verdict(
        status="READY",
        forum=forum,
        reasons=[
            get_rule_reason("RBI-PRE-01"),
            get_rule_reason("RBI-LIM-01"),
            get_rule_reason("RBI-COURT-01"),
        ],
        missing=[],
        next=[
            "You meet the prerequisites and timeline to file your complaint with the RBI Ombudsman.",
            "Download your RBI Ombudsman complaint draft and lodge it at https://cms.rbi.org.in or via CRPC Chandigarh.",
        ],
    )


def _evaluate_insurance(state: ComplaintState, today: date, ceiling: int) -> Verdict:
    """Evaluate insurance complaints against INS-PRE-01, INS-LIM-01, INS-VAL-01, INS-COURT-01."""
    forum = "Insurance Ombudsman"
    claim_val = state.claim_amount if state.claim_amount is not None else state.amount_paid

    # Blocking check 1: Court or consumer forum case already pending
    if state.court_case_pending is True:
        return Verdict(
            status="BLOCKED",
            forum=forum,
            reasons=[get_rule_reason("INS-COURT-01")],
            missing=[],
            next=[
                "Because proceedings on the same subject matter are pending or decided before a court or consumer forum, the Insurance Ombudsman cannot entertain this complaint.",
            ],
        )

    # Blocking check 2: Claim value exceeds Insurance Ombudsman ceiling (INS-VAL-01)
    if claim_val is not None and claim_val > ceiling:
        target_consumer_forum = consumer_forum_for_amount(claim_val)
        return Verdict(
            status="WRONG_FORUM",
            forum=target_consumer_forum,
            reasons=[
                get_rule_reason(
                    "INS-VAL-01",
                    f"Claim amount {format_inr(claim_val)} exceeds the Insurance Ombudsman ceiling of {format_inr(float(ceiling))}",
                ),
                get_rule_reason("CPA-JUR-01"),
            ],
            missing=[],
            next=[
                f"Your claim of {format_inr(claim_val)} exceeds the Insurance Ombudsman limit ({format_inr(float(ceiling))}).",
                f"File your complaint before the {target_consumer_forum} under the Consumer Protection Act, 2019 after sending a formal legal notice.",
            ],
        )

    # Blocking check 3: Did the user complain in writing to the insurer first?
    if state.prior_complaint is False:
        return Verdict(
            status="BLOCKED",
            forum="Insurer Grievance Redressal Officer (Step-1 Mandatory before Insurance Ombudsman)",
            reasons=[get_rule_reason("INS-PRE-01")],
            missing=[],
            next=[
                "Send the generated Step-1 written grievance letter to your insurer's Grievance Redressal Officer (GRO) first.",
                "Wait 30 days (1 month) for a reply or until the insurer rejects your representation before approaching the Insurance Ombudsman.",
            ],
            earliest_filing_date=(today + timedelta(days=OMBUDSMAN_WAIT_DAYS)).isoformat(),
        )

    if state.prior_complaint is None:
        return Verdict(
            status="NEED_INFO",
            forum=forum,
            reasons=[get_rule_reason("INS-PRE-01")],
            missing=["prior_complaint"],
            next=["Confirm whether you have sent a written complaint to the insurer first."],
        )

    # prior_complaint is True: check date
    comp_date_str = state.prior_complaint_date or state.event_date
    comp_date = parse_iso_date(comp_date_str)
    if comp_date is None:
        return Verdict(
            status="NEED_INFO",
            forum=forum,
            reasons=[get_rule_reason("INS-PRE-01"), get_rule_reason("INS-LIM-01")],
            missing=["prior_complaint_date"],
            next=["Provide the date of your written complaint or the insurer's rejection."],
        )

    elapsed_days = (today - comp_date).days
    earliest_date = (comp_date + timedelta(days=OMBUDSMAN_WAIT_DAYS)).isoformat()

    if elapsed_days < OMBUDSMAN_WAIT_DAYS and state.reply_status != "unsatisfactory":
        return Verdict(
            status="BLOCKED",
            forum=forum,
            reasons=[
                get_rule_reason(
                    "INS-PRE-01",
                    f"Only {max(0, elapsed_days)} days elapsed since complaint on {comp_date.isoformat()}; 30-day wait ends on {earliest_date}",
                )
            ],
            missing=[],
            next=[
                f"Wait until {earliest_date} (30 days from your written complaint to the insurer) before filing with the Insurance Ombudsman, unless the insurer rejects your complaint earlier.",
            ],
            earliest_filing_date=earliest_date,
        )

    # Check 1-year limitation period (INS-LIM-01)
    if state.reply_status == "none":
        deadline = add_years(comp_date, OMBUDSMAN_LIMITATION_YEARS) + timedelta(days=OMBUDSMAN_WAIT_DAYS)
    else:
        deadline = add_years(comp_date, OMBUDSMAN_LIMITATION_YEARS)

    if today > deadline:
        return Verdict(
            status="TOO_LATE",
            forum=forum,
            reasons=[
                get_rule_reason(
                    "INS-LIM-01",
                    f"1-year limitation window expired on {deadline.isoformat()}",
                )
            ],
            missing=[],
            next=[
                "The 1-year time limit to approach the Insurance Ombudsman has expired (though Rule 14 allows the Ombudsman to condone delay for valid documented reasons).",
                "Alternatively, check whether you are still within the 2-year limitation period to file in a Consumer Commission.",
            ],
        )

    if claim_val is None:
        return Verdict(
            status="NEED_INFO",
            forum=forum,
            reasons=[get_rule_reason("INS-VAL-01")],
            missing=["claim_amount"],
            next=["Provide the insurance claim amount in rupees to verify pecuniary jurisdiction."],
        )

    if state.desired_forum and state.desired_forum not in {"Ombudsman", "Insurance Ombudsman"}:
        return Verdict(
            status="WRONG_FORUM",
            forum=forum,
            reasons=[get_rule_reason("INS-VAL-01"), get_rule_reason("INS-PRE-01")],
            missing=[],
            next=[
                f"You mentioned {state.desired_forum}, but for personal insurance claims up to {format_inr(float(ceiling))}, the fast, cost-free statutory forum is the {forum} (https://www.cioins.co.in).",
            ],
        )

    return Verdict(
        status="READY",
        forum=forum,
        reasons=[
            get_rule_reason("INS-PRE-01"),
            get_rule_reason("INS-LIM-01"),
            get_rule_reason("INS-VAL-01"),
            get_rule_reason("INS-COURT-01"),
        ],
        missing=[],
        next=[
            "Your insurance grievance satisfies the prerequisite representation, 1-year limitation, and pecuniary limit.",
            "Download your Insurance Ombudsman complaint draft and submit it via Bima Bharosa / Council for Insurance Ombudsmen (cioins.co.in).",
        ],
    )


def _evaluate_consumer(state: ComplaintState, today: date) -> Verdict:
    """Evaluate consumer complaints against CPA-LIM-01 and CPA-JUR-01."""
    ev_date = parse_iso_date(state.event_date)
    correct_forum = (
        consumer_forum_for_amount(state.amount_paid)
        if state.amount_paid is not None
        else "District Commission"
    )

    # Blocking check 1: If event_date is known and > 2 years old -> TOO_LATE immediately
    if ev_date is not None:
        deadline = add_years(ev_date, CPA_LIMITATION_YEARS)
        if today > deadline:
            return Verdict(
                status="TOO_LATE",
                forum=correct_forum,
                reasons=[
                    get_rule_reason(
                        "CPA-LIM-01",
                        f"Cause of action date {ev_date.isoformat()} is more than 2 years before {today.isoformat()} (2-year limit ended on {deadline.isoformat()})",
                    )
                ],
                missing=[],
                next=[
                    "Send a formal legal notice to the seller/company first to attempt direct settlement.",
                    "Under Section 69(2) of the Consumer Protection Act, 2019, a Consumer Commission may still entertain a late complaint if you file a written application showing 'sufficient cause' (such as medical emergency or continuous written assurances from the seller) for condonation of delay.",
                ],
            )

    # Blocking check 2: If amount_paid is known and desired_forum differs from correct_forum -> WRONG_FORUM
    if state.amount_paid is not None and state.desired_forum:
        if state.desired_forum != correct_forum:
            claimed_note = (
                f" Consideration paid is {format_inr(state.amount_paid)}"
                + (
                    f" (even though compensation claimed is {format_inr(state.amount_claimed)})"
                    if state.amount_claimed is not None
                    else ""
                )
                + f", which places jurisdiction in the {correct_forum}, not {state.desired_forum}."
            )
            return Verdict(
                status="WRONG_FORUM",
                forum=correct_forum,
                reasons=[get_rule_reason("CPA-JUR-01", claimed_note.strip())],
                missing=[],
                next=[
                    f"Send a pre-litigation legal notice to the seller/company first demanding resolution within 15 days.",
                    f"File your complaint in the {correct_forum} (jurisdiction is set by the consideration paid of {format_inr(state.amount_paid)}, not the compensation claimed).",
                ],
            )

    # Check missing required slots for Consumer: amount_paid and event_date
    if state.amount_paid is None:
        return Verdict(
            status="NEED_INFO",
            forum="Consumer Commission",
            reasons=[get_rule_reason("CPA-JUR-01")],
            missing=["amount_paid"],
            next=["Provide the actual consideration/amount paid for the goods or service."],
        )

    if ev_date is None:
        return Verdict(
            status="NEED_INFO",
            forum=correct_forum,
            reasons=[get_rule_reason("CPA-LIM-01")],
            missing=["event_date"],
            next=["Provide the date of purchase or cause of action to check the 2-year limitation period."],
        )

    return Verdict(
        status="READY",
        forum=correct_forum,
        reasons=[
            get_rule_reason("CPA-LIM-01"),
            get_rule_reason("CPA-JUR-01"),
        ],
        missing=[],
        next=[
            "Send the generated formal legal notice to the seller/company first (recommended pre-filing step).",
            f"If unresolved, file your consumer complaint with evidence checklist before the {correct_forum} via e-Daakhil (edaakhil.nic.in).",
        ],
    )


def determine_turn_outcome(
    state: ComplaintState,
    lang: str = "hi-IN",
    today_str: Optional[str] = None,
    insurance_ceiling: Optional[int] = None,
) -> Tuple[ComplaintState, Verdict, Optional[str], Optional[str], PhaseType]:
    """Evaluate state and compute next_question, readback, and phase for /api/turn."""
    verdict = evaluate_state(state, today_str=today_str, insurance_ceiling=insurance_ceiling)
    updated_state = state.model_copy(deep=True)

    if verdict.status == "NEED_INFO" and verdict.missing:
        missing_slot = verdict.missing[0]
        updated_state.awaiting = missing_slot
        question = follow_up_question_for_slot(missing_slot, lang=lang)
        phase: PhaseType = "follow_up" if len(updated_state.transcripts) > 0 else "intake"
        return updated_state, verdict, question, None, phase

    if verdict.status == "READY":
        if not updated_state.confirmed:
            updated_state.awaiting = "confirm"
            readback = build_readback_speech(updated_state, lang=lang)
            confirm_prompt = (
                "Are these details correct? Say Yes to confirm."
                if lang.lower().startswith("en")
                else "Kya yeh jaankari sahi hai? Haan bolkar confirm karein."
            )
            return updated_state, verdict, confirm_prompt, readback, "confirm"
        updated_state.awaiting = None
        return updated_state, verdict, None, None, "complete"

    # For BLOCKED, WRONG_FORUM, TOO_LATE: verdict is immediately actionable
    updated_state.awaiting = None
    return updated_state, verdict, None, None, "complete"
