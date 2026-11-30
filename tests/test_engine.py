"""Unit tests for the deterministic rules engine covering all statuses, branches, and boundary values."""

from __future__ import annotations

import pytest

from app.engine import (
    determine_turn_outcome,
    evaluate_state,
    follow_up_question_for_slot,
)
from app.models import ComplaintState

TODAY = "2026-11-29"


def test_unknown_domain_returns_need_info() -> None:
    state = ComplaintState(domain="unknown")
    verdict = evaluate_state(state, today_str=TODAY)
    assert verdict.status == "NEED_INFO"
    assert verdict.missing == ["domain"]


def test_bank_no_prior_complaint_blocked() -> None:
    state = ComplaintState(domain="bank", amount_paid=25000.0, prior_complaint=False)
    verdict = evaluate_state(state, today_str=TODAY)
    assert verdict.status == "BLOCKED"
    assert any(r.rule_id == "RBI-PRE-01" for r in verdict.reasons)
    assert verdict.earliest_filing_date == "2026-12-29"


def test_bank_29_days_vs_exactly_30_days_boundary() -> None:
    # 29 days elapsed (2026-10-31 to 2026-11-29) with no reply -> BLOCKED
    state_29 = ComplaintState(
        domain="bank",
        amount_paid=40000.0,
        prior_complaint=True,
        prior_complaint_date="2026-10-31",
        reply_status="none",
    )
    v29 = evaluate_state(state_29, today_str=TODAY)
    assert v29.status == "BLOCKED"
    assert v29.earliest_filing_date == "2026-11-30"
    assert any(r.rule_id == "RBI-PRE-01" for r in v29.reasons)

    # Exactly 30 days elapsed (2026-10-30 to 2026-11-29) -> READY
    state_30 = ComplaintState(
        domain="bank",
        amount_paid=40000.0,
        prior_complaint=True,
        prior_complaint_date="2026-10-30",
        reply_status="none",
    )
    v30 = evaluate_state(state_30, today_str=TODAY)
    assert v30.status == "READY"
    assert v30.forum == "RBI Ombudsman"


def test_bank_unsatisfactory_reply_within_30_days_is_ready() -> None:
    # Even if only 10 days elapsed, an unsatisfactory reply allows immediate escalation
    state = ComplaintState(
        domain="bank",
        amount_paid=15000.0,
        prior_complaint=True,
        prior_complaint_date="2026-11-19",
        reply_status="unsatisfactory",
    )
    verdict = evaluate_state(state, today_str=TODAY)
    assert verdict.status == "READY"
    assert verdict.forum == "RBI Ombudsman"


def test_bank_limitation_boundary_rbios_2026_90_days_and_120_days() -> None:
    # Under RB-IOS 2026 (Q16 & Q17): 90 days from entity reply, or 90 days after 30-day window (120 days) if no reply.
    # Unsatisfactory reply exactly 90 days ago (2026-08-31 to 2026-11-29 is 90 days) -> READY
    s_exact_90d = ComplaintState(
        domain="bank",
        amount_paid=50000.0,
        prior_complaint=True,
        prior_complaint_date="2026-08-31",
        reply_status="unsatisfactory",
    )
    assert evaluate_state(s_exact_90d, today_str=TODAY).status == "READY"

    # Unsatisfactory reply 91 days ago (2026-08-30 to 2026-11-29 is 91 days) -> TOO_LATE
    s_late_91d = ComplaintState(
        domain="bank",
        amount_paid=50000.0,
        prior_complaint=True,
        prior_complaint_date="2026-08-30",
        reply_status="unsatisfactory",
    )
    v_late = evaluate_state(s_late_91d, today_str=TODAY)
    assert v_late.status == "TOO_LATE"
    assert any(r.rule_id == "RBI-LIM-01" for r in v_late.reasons)

    # No reply: 30 + 90 = 120 days boundary (2026-08-01 + 120d == 2026-11-29) -> READY
    s_no_reply_ok = ComplaintState(
        domain="bank",
        amount_paid=50000.0,
        prior_complaint=True,
        prior_complaint_date="2026-08-01",
        reply_status="none",
    )
    assert evaluate_state(s_no_reply_ok, today_str=TODAY).status == "READY"

    # No reply: 121 days ago (2026-07-31 to 2026-11-29 is 121 days) -> TOO_LATE
    s_no_reply_late = ComplaintState(
        domain="bank",
        amount_paid=50000.0,
        prior_complaint=True,
        prior_complaint_date="2026-07-31",
        reply_status="none",
    )
    assert evaluate_state(s_no_reply_late, today_str=TODAY).status == "TOO_LATE"


def test_bank_and_insurance_court_case_pending_blocked() -> None:
    s_bank = ComplaintState(domain="bank", court_case_pending=True)
    vb = evaluate_state(s_bank, today_str=TODAY)
    assert vb.status == "BLOCKED"
    assert any(r.rule_id == "RBI-COURT-01" for r in vb.reasons)

    s_ins = ComplaintState(domain="insurance", court_case_pending=True)
    vi = evaluate_state(s_ins, today_str=TODAY)
    assert vi.status == "BLOCKED"
    assert any(r.rule_id == "INS-COURT-01" for r in vi.reasons)


def test_insurance_branches_and_ceiling_boundaries() -> None:
    # Blocked when no prior complaint to insurer
    s_no_prior = ComplaintState(domain="insurance", claim_amount=500000.0, prior_complaint=False)
    v_no_prior = evaluate_state(s_no_prior, today_str=TODAY)
    assert v_no_prior.status == "BLOCKED"
    assert any(r.rule_id == "INS-PRE-01" for r in v_no_prior.reasons)

    # Ready when complained > 30 days ago and within ceiling
    s_ready = ComplaintState(
        domain="insurance",
        claim_amount=500000.0,
        prior_complaint=True,
        prior_complaint_date="2026-10-15",
        reply_status="unsatisfactory",
    )
    v_ready = evaluate_state(s_ready, today_str=TODAY)
    assert v_ready.status == "READY"
    assert v_ready.forum == "Insurance Ombudsman"

    # Ceiling test with configured Rs 30,00,000 ceiling (boundary: 30,00,000 READY, 30,00,001 WRONG_FORUM)
    s_30l = s_ready.model_copy(update={"claim_amount": 3_000_000.0})
    assert evaluate_state(s_30l, today_str=TODAY, insurance_ceiling=3_000_000).status == "READY"

    s_30l_plus = s_ready.model_copy(update={"claim_amount": 3_000_001.0})
    v_30l_plus = evaluate_state(s_30l_plus, today_str=TODAY, insurance_ceiling=3_000_000)
    assert v_30l_plus.status == "WRONG_FORUM"
    assert v_30l_plus.forum == "District Commission"
    assert any(r.rule_id == "INS-VAL-01" for r in v_30l_plus.reasons)

    # Ceiling test with official Rs 50,00,000 ceiling (boundary: 50,00,000 READY, 50,00,001 WRONG_FORUM -> State Commission)
    s_50l = s_ready.model_copy(update={"claim_amount": 5_000_000.0})
    assert evaluate_state(s_50l, today_str=TODAY, insurance_ceiling=5_000_000).status == "READY"

    s_50l_plus = s_ready.model_copy(update={"claim_amount": 5_000_001.0})
    v_50l_plus = evaluate_state(s_50l_plus, today_str=TODAY, insurance_ceiling=5_000_000)
    assert v_50l_plus.status == "WRONG_FORUM"
    assert v_50l_plus.forum == "State Commission"


def test_consumer_limitation_exactly_2_years_boundary() -> None:
    # Exactly 2 years ago (2024-11-29 to 2026-11-29) -> READY
    s_exact = ComplaintState(
        domain="consumer",
        amount_paid=65000.0,
        event_date="2024-11-29",
    )
    v_exact = evaluate_state(s_exact, today_str=TODAY)
    assert v_exact.status == "READY"
    assert v_exact.forum == "District Commission"

    # 2 years + 1 day ago (2024-11-28 to 2026-11-29) -> TOO_LATE
    s_late = ComplaintState(
        domain="consumer",
        amount_paid=65000.0,
        event_date="2024-11-28",
    )
    v_late = evaluate_state(s_late, today_str=TODAY)
    assert v_late.status == "TOO_LATE"
    assert any(r.rule_id == "CPA-LIM-01" for r in v_late.reasons)
    assert any("condonation" in step.lower() or "section 69" in step.lower() for step in v_late.next)


def test_consumer_pecuniary_jurisdiction_boundaries_and_wrong_forum() -> None:
    # Exactly Rs 50,00,000 -> District Commission
    s_50l = ComplaintState(domain="consumer", amount_paid=5_000_000.0, event_date="2026-10-01")
    v_50l = evaluate_state(s_50l, today_str=TODAY)
    assert v_50l.status == "READY"
    assert v_50l.forum == "District Commission"

    # Rs 50,00,001 -> State Commission
    s_50l_1 = ComplaintState(domain="consumer", amount_paid=5_000_001.0, event_date="2026-10-01")
    v_50l_1 = evaluate_state(s_50l_1, today_str=TODAY)
    assert v_50l_1.status == "READY"
    assert v_50l_1.forum == "State Commission"

    # Exactly Rs 2,00,00,000 -> State Commission
    s_2cr = ComplaintState(domain="consumer", amount_paid=20_000_000.0, event_date="2026-10-01")
    v_2cr = evaluate_state(s_2cr, today_str=TODAY)
    assert v_2cr.status == "READY"
    assert v_2cr.forum == "State Commission"

    # Rs 2,00,00,001 -> National Commission
    s_2cr_1 = ComplaintState(domain="consumer", amount_paid=20_000_001.0, event_date="2026-10-01")
    v_2cr_1 = evaluate_state(s_2cr_1, today_str=TODAY)
    assert v_2cr_1.status == "READY"
    assert v_2cr_1.forum == "National Commission"

    # Consideration paid Rs 65,000, compensation claimed Rs 60,00,000, desired State Commission -> WRONG_FORUM
    s_wrong = ComplaintState(
        domain="consumer",
        amount_paid=65_000.0,
        amount_claimed=6_000_000.0,
        event_date="2026-10-29",
        desired_forum="State Commission",
    )
    v_wrong = evaluate_state(s_wrong, today_str=TODAY)
    assert v_wrong.status == "WRONG_FORUM"
    assert v_wrong.forum == "District Commission"
    assert any(r.rule_id == "CPA-JUR-01" for r in v_wrong.reasons)


def test_follow_up_questions_are_12_words_or_fewer() -> None:
    slots = [
        "domain",
        "prior_complaint",
        "prior_complaint_date",
        "reply_status",
        "amount_paid",
        "claim_amount",
        "event_date",
        "party_name",
        "court_case_pending",
    ]
    for slot in slots:
        for lang in ("hi-IN", "en-IN"):
            q = follow_up_question_for_slot(slot, lang=lang)
            words = q.split()
            assert len(words) <= 12, f"Question for {slot} ({lang}) exceeds 12 words: {q}"
            assert q.count("?") == 1, f"Must ask only ONE question per turn: {q}"


def test_determine_turn_outcome_readback_before_final_ready() -> None:
    state = ComplaintState(
        domain="consumer",
        amount_paid=65000.0,
        event_date="2026-10-29",
        party_name="Voltas Limited",
        confirmed=False,
    )
    updated, verdict, next_q, readback, phase = determine_turn_outcome(state, lang="en-IN", today_str=TODAY)
    assert verdict.status == "READY"
    assert phase == "confirm"
    assert updated.awaiting == "confirm"
    assert readback is not None
    assert "sixty-five thousand rupees" in readback
    assert "Voltas Limited" in readback

    # Once confirmed=True -> phase="complete"
    state_confirmed = updated.model_copy(update={"confirmed": True})
    updated2, verdict2, next_q2, readback2, phase2 = determine_turn_outcome(
        state_confirmed, lang="en-IN", today_str=TODAY
    )
    assert verdict2.status == "READY"
    assert phase2 == "complete"
    assert readback2 is None
    assert next_q2 is None
