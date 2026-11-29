"""Unit tests for PDF (fpdf2) and HTML print-view document generator."""

from __future__ import annotations

from app.docs import (
    build_document_sections,
    generate_document_html,
    generate_document_pdf,
)
from app.models import ComplaintState

TODAY = "2026-11-29"


def test_step1_bank_grievance_letter_pdf_and_html() -> None:
    state = ComplaintState(
        domain="bank",
        party_name="State Bank of India (SBI)",
        amount_paid=25000.0,
        event_date="2026-11-28",
        prior_complaint=False,
    )
    pdf_bytes = generate_document_pdf(state, today_str=TODAY)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000

    html_out = generate_document_html(state, today_str=TODAY)
    assert "Guidance only, not legal advice" in html_out
    assert "RBI-PRE-01" in html_out
    assert "[Your full name]" in html_out
    assert "2026-12-29" in html_out  # 30-day reminder date stamp


def test_insurance_ombudsman_complaint_draft_pdf_and_html() -> None:
    state = ComplaintState(
        domain="insurance",
        party_name="Star Health and Allied Insurance",
        claim_amount=500000.0,
        event_date="2026-10-10",
        prior_complaint=True,
        prior_complaint_date="2026-10-15",
        reply_status="unsatisfactory",
        confirmed=True,
    )
    pdf_bytes = generate_document_pdf(state, today_str=TODAY)
    assert pdf_bytes.startswith(b"%PDF")

    html_out = generate_document_html(state, today_str=TODAY)
    assert "Insurance Ombudsman" in html_out
    assert "INS-PRE-01" in html_out
    assert "INS-LIM-01" in html_out
    assert "INS-VAL-01" in html_out
    assert "Guidance only, not legal advice" in html_out
    assert "[Your full name]" in html_out


def test_consumer_complaint_pack_legal_notice_and_checklist() -> None:
    state = ComplaintState(
        domain="consumer",
        party_name="Voltas Limited",
        amount_paid=65000.0,
        amount_claimed=6000000.0,
        event_date="2026-10-29",
        desired_forum="State Commission",
    )
    pdf_bytes = generate_document_pdf(state, today_str=TODAY)
    assert pdf_bytes.startswith(b"%PDF")

    title, rule_ids, sections = build_document_sections(state, today_str=TODAY)
    assert "District Commission" in title
    assert "CPA-JUR-01" in rule_ids
    assert len(sections) == 3  # Legal Notice, Consumer Complaint Draft, Evidence Checklist

    html_out = generate_document_html(state, today_str=TODAY)
    assert "PRE-LITIGATION FORMAL LEGAL NOTICE" in html_out
    assert "MANDATORY EVIDENCE" in html_out
    assert "Guidance only, not legal advice" in html_out
    assert "[Your full name]" in html_out
