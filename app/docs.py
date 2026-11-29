"""Deterministic PDF (fpdf2) and printable HTML document generator for ShikayatSetu.

Generates English statutory pre-flight documents with placeholders like [Your full name]
for details not provided by the user, cites the rule IDs relied upon, and includes
the mandatory footer: "Guidance only, not legal advice".
"""

from __future__ import annotations

from datetime import timedelta
import html
from typing import List, Optional, Tuple

from fpdf import FPDF

from app.engine import evaluate_state
from app.extract import format_inr, resolve_today
from app.models import ComplaintState, Verdict


def _ascii_safe(text: str) -> str:
    """Convert text to Latin-1 safe string for core PDF fonts without losing meaning."""
    replacements = {
        "₹": "Rs ",
        "—": "-",
        "–": "-",
        "“": '"',
        "”": '"',
        "’": "'",
        "‘": "'",
        "•": "*",
        "…": "...",
    }
    out = text
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out.encode("latin-1", errors="replace").decode("latin-1")


class ShikayatPDF(FPDF):
    """Custom FPDF document with statutory rule citations and mandatory legal-guidance footer."""

    def __init__(self, rule_ids: List[str], doc_title: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.rule_ids = rule_ids
        self.doc_title = doc_title
        self.set_auto_page_break(auto=True, margin=20)

    def header(self) -> None:
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(30, 58, 138)
        self.cell(
            0,
            7,
            _ascii_safe(f"SHIKAYATSETU PRE-FLIGHT DOCUMENT | {self.doc_title}"),
            new_x="LMARGIN",
            new_y="NEXT",
            align="L",
        )
        self.set_draw_color(30, 58, 138)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_draw_color(180, 180, 180)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(80, 80, 80)
        rules_str = ", ".join(self.rule_ids) if self.rule_ids else "Deterministic Pre-Flight Rules"
        footer_text = f"Guidance only, not legal advice | Rules relied on: {rules_str} | Page {self.page_no()}"
        self.cell(0, 6, _ascii_safe(footer_text), align="C")


def build_document_sections(
    state: ComplaintState,
    today_str: Optional[str] = None,
) -> Tuple[str, List[str], List[Tuple[str, List[str]]]]:
    """Build structured document title, cited rule IDs, and (heading, paragraphs) sections."""
    today = resolve_today(today_str)
    verdict: Verdict = evaluate_state(state, today_str=today.isoformat())
    rule_ids = [r.rule_id for r in verdict.reasons]
    if not rule_ids:
        if state.domain == "bank":
            rule_ids = ["RBI-PRE-01", "RBI-LIM-01", "RBI-COURT-01"]
        elif state.domain == "insurance":
            rule_ids = ["INS-PRE-01", "INS-LIM-01", "INS-VAL-01", "INS-COURT-01"]
        else:
            rule_ids = ["CPA-LIM-01", "CPA-JUR-01"]

    party = state.party_name or "[Name of Opposite Party / Bank / Insurer / Seller]"
    ref_no = state.reference_no or "[Account / Policy / Order / Reference Number]"
    event_date = state.event_date or "[Date of Transaction / Purchase / Cause of Action]"
    prior_date = state.prior_complaint_date or state.event_date or "[Date of Step-1 Written Complaint]"
    primary_amount = (
        state.claim_amount
        if (state.domain == "insurance" and state.claim_amount is not None)
        else state.amount_paid
    )
    amount_str = format_inr(primary_amount) if primary_amount is not None else "[Disputed / Paid Amount in INR]"
    claimed_str = (
        format_inr(state.amount_claimed)
        if state.amount_claimed is not None
        else amount_str
    )

    # Case (a): Step-1 Grievance Letter to a Bank or Insurer with Date-Stamped Reminder
    if state.domain in {"bank", "insurance"} and (
        state.prior_complaint is False
        or (verdict.status == "BLOCKED" and any(r in rule_ids for r in ("RBI-PRE-01", "INS-PRE-01")))
    ):
        entity_label = "Bank / Regulated Entity" if state.domain == "bank" else "Insurance Company"
        omb_label = "RBI Ombudsman (https://cms.rbi.org.in)" if state.domain == "bank" else "Insurance Ombudsman (https://www.cioins.co.in)"
        scheme_label = (
            "Reserve Bank - Integrated Ombudsman Scheme (RB-IOS)"
            if state.domain == "bank"
            else "Insurance Ombudsman Rules, 2017"
        )
        base_d = resolve_today(state.prior_complaint_date) if state.prior_complaint else today
        escalation_date = verdict.earliest_filing_date or (base_d + timedelta(days=30)).isoformat()

        title = f"Step-1 Formal Grievance Letter & 30-Day Escalation Reminder ({entity_label})"
        sections: List[Tuple[str, List[str]]] = [
            (
                "1. STEP-1 WRITTEN GRIEVANCE REPRESENTATION",
                [
                    f"Date: {today.isoformat()}",
                    f"To: The Nodal Grievance Redressal Officer, {party}",
                    "Address: [Branch / Registered Grievance Cell Address]",
                    "From: [Your full name], [Your full postal address], Mobile: [Your mobile number], Email: [Your email address]",
                    f"Subject: Formal Step-1 Grievance regarding {ref_no} - Disputed Amount: {amount_str}",
                    "Dear Sir / Madam,",
                    f"1. I am a customer / policyholder of {party} holding reference / account / policy number {ref_no}.",
                    f"2. On {event_date}, a grievance arose involving an amount of {amount_str}. Specifically: [Briefly state exact issue: unauthorised debit / failed transaction / wrongfully rejected insurance claim].",
                    f"3. Despite the deficiency in service, my grievance remains unresolved. I request you to resolve this complaint, process the refund / claim of {amount_str}, and provide a written final response within 30 days of receipt of this representation.",
                    f"4. Please treat this letter as my mandatory Step-1 written complaint under the {scheme_label} (Rule ID: {', '.join(rule_ids)}). If I do not receive a satisfactory resolution within 30 days, I shall escalate this matter to the {omb_label}.",
                    "Yours faithfully,",
                    "Signature: _______________________",
                    "Name: [Your full name]",
                ],
            ),
            (
                "2. DATE-STAMPED 30-DAY ESCALATION REMINDER & TRACKER",
                [
                    f"[DATE STAMP] Step-1 Grievance Generated / Sent Date: {base_d.isoformat()}",
                    f"[DATE STAMP] Earliest Statutory Ombudsman Escalation Date (30 Days): {escalation_date}",
                    f"Target Escalation Forum after 30 Days (or earlier upon rejection): {omb_label}",
                    "Mandatory Action Checklist:",
                    "* Send the above letter via registered email, official grievance portal, or Speed Post with acknowledgement due.",
                    "* Record the Complaint / Ticket Number and save a PDF/screenshot of the dated delivery receipt.",
                    f"* Calendar Reminder: On {escalation_date} (or immediately if you receive an unsatisfactory final reply earlier), file your Ombudsman complaint within the 1-year statutory limitation window.",
                ],
            ),
        ]
        return title, rule_ids, sections

    # Case (b): RBI or Insurance Ombudsman Complaint Draft
    if state.domain in {"bank", "insurance"} and verdict.forum in {"RBI Ombudsman", "Insurance Ombudsman"}:
        is_bank = state.domain == "bank"
        omb_name = "RBI Ombudsman" if is_bank else "Insurance Ombudsman"
        portal_info = (
            "Online Portal: https://cms.rbi.org.in | Physical/Email: Centralised Receipt and Processing Centre (CRPC), RBI, Sector 17, Chandigarh - 160017 (crpc@rbi.org.in)"
            if is_bank
            else "Online Portal: https://www.cioins.co.in (Bima Bharosa) | Territorial Office of the Insurance Ombudsman"
        )
        scheme_name = (
            "Reserve Bank - Integrated Ombudsman Scheme (RB-IOS)"
            if is_bank
            else "Insurance Ombudsman Rules, 2017"
        )
        title = f"{omb_name} Complaint Draft ({scheme_name})"
        sections = [
            (
                f"1. FORMAL COMPLAINT BEFORE THE {omb_name.upper()}",
                [
                    f"Date of Filing: {today.isoformat()}",
                    f"Forum: Office of the {omb_name}",
                    f"Submission Channel: {portal_info}",
                    "Complainant Details: [Your full name], [Your postal address], Mobile: [Your mobile number], Email: [Your email address]",
                    f"Name of Regulated Entity / Insurer: {party}",
                    f"Account / Policy / Claim / Transaction Reference No.: {ref_no}",
                ],
            ),
            (
                "2. STATUTORY MAINTAINABILITY & TIMELINE DECLARATION",
                [
                    f"1. Prerequisite Step-1 Written Complaint (Rule {rule_ids[0]}): Submitted in writing to {party} on {prior_date}.",
                    f"2. Entity Reply Status: {state.reply_status.capitalize() if state.reply_status else 'No satisfactory resolution within 30 days'}.",
                    f"3. Limitation Period Compliance: Filed within the statutory window from the Step-1 representation / reply date ({prior_date}).",
                    "4. Non-Pendency Declaration: I hereby declare that the subject matter of this grievance is NOT pending before, nor has it been settled or decided on merits by, any Court, Tribunal, Consumer Disputes Redressal Commission, or Arbitrator.",
                ],
            ),
            (
                "3. FACTS OF THE GRIEVANCE & RELIEF SOUGHT",
                [
                    f"1. Cause of Action Date: {event_date}",
                    f"2. Quantum of Loss / Claim Amount: {amount_str}",
                    "3. Summary of Facts: [State chronologically: (a) policy/account details, (b) incident on event date, (c) written complaint submitted to entity, and (d) entity's failure to resolve or wrongful rejection].",
                    f"4. Relief Sought: Direct {party} to pay / refund {amount_str} along with applicable statutory interest and compensation for deficiency in service.",
                    "Complainant Signature: _______________________",
                    "Name: [Your full name]",
                ],
            ),
            (
                "4. MANDATORY ANNEXURES CHECKLIST",
                [
                    "[ ] Copy of Step-1 written complaint sent to the Bank / Insurer with date proof.",
                    "[ ] Copy of the rejection letter / unsatisfactory reply received (if any).",
                    "[ ] Copy of Account Statement / Insurance Policy & Claim Discharge / Hospital or Transaction receipts.",
                    "[ ] Copy of KYC document (PAN / Aadhaar / Passport / Voter ID).",
                ],
            ),
        ]
        return title, rule_ids, sections

    # Case (c): Consumer Complaint Draft + Pre-Litigation Legal Notice + Evidence Checklist
    target_forum = verdict.forum if "Commission" in verdict.forum else "District Commission"
    title = f"Consumer Complaint Pack: Legal Notice + {target_forum} Draft + Evidence Checklist"
    condonation_note = (
        f"IMPORTANT LIMITATION NOTE (CPA-LIM-01): The cause of action date ({event_date}) is more than 2 years prior to {today.isoformat()}. You MUST attach an Application for Condonation of Delay under Section 69(2) of the Consumer Protection Act, 2019 demonstrating sufficient cause for the delay."
        if verdict.status == "TOO_LATE"
        else f"Limitation Compliance (CPA-LIM-01): Cause of action arose on {event_date}, which is within the 2-year statutory limitation period under Section 69(1) of the Consumer Protection Act, 2019."
    )

    sections = [
        (
            "1. PRE-LITIGATION FORMAL LEGAL NOTICE (SEND FIRST BEFORE FILING)",
            [
                f"Date: {today.isoformat()}",
                "REGISTERED A.D. / SPEED POST / EMAIL",
                f"To: {party}, [Registered Office Address of Seller / Manufacturer / Service Provider]",
                "From: [Your full name], [Your full postal address], Mobile: [Your mobile number], Email: [Your email address]",
                f"Subject: FINAL LEGAL NOTICE FOR DEFECTIVE GOODS / DEFICIENCY IN SERVICE (Ref: {ref_no})",
                "Sir / Madam,",
                f"1. On {event_date}, I paid a consideration of {amount_str} to {party} towards purchase / service under invoice / reference {ref_no}.",
                "2. The goods delivered / services rendered suffer from serious defects and deficiency in service within the meaning of Section 2(10) and Section 2(11) of the Consumer Protection Act, 2019: [Describe the defect, non-delivery, or refusal to refund/repair].",
                f"3. I hereby call upon you to refund / pay {amount_str} (along with compensation towards harassment and costs totaling {claimed_str}) within 15 days of receipt of this Legal Notice, failing which I shall file a formal complaint before the {target_forum} at your risk as to costs and consequences.",
                "Signature: _______________________",
                "Name: [Your full name]",
            ],
        ),
        (
            f"2. CONSUMER COMPLAINT DRAFT — BEFORE THE HON'BLE {target_forum.upper()}",
            [
                f"IN THE HON'BLE {target_forum.upper()} AT [Name of District / State / New Delhi]",
                "Consumer Complaint No. ______ of 2026 (Under the Consumer Protection Act, 2019)",
                "IN THE MATTER OF:",
                "Complainant: [Your full name], S/o or D/o or W/o [Parent/Spouse Name], R/o [Your full postal address], Email: [Your email], Mobile: [Your mobile number]",
                "VERSUS",
                f"Opposite Party: {party}, through its Managing Director / Authorized Signatory, Address: [Full address of Opposite Party]",
                "MOST RESPECTFULLY SHOWETH:",
                f"1. Consumer Status: The Complainant purchased goods / availed services from the Opposite Party for personal use for a consideration paid of {amount_str} on {event_date} (Invoice/Ref: {ref_no}) and is a 'consumer' under Section 2(7) of the Consumer Protection Act, 2019.",
                f"2. Facts of the Case: [Detail the transaction on {event_date}, the defect or deficiency discovered, and the Opposite Party's failure to remedy it despite the Legal Notice].",
                f"3. Pecuniary Jurisdiction (Rule CPA-JUR-01): Under the Consumer Protection (Jurisdiction of the District Commission, the State Commission and the National Commission) Rules, 2021, pecuniary jurisdiction is determined strictly by the value of goods or services paid as consideration. Since the consideration paid is {amount_str}, this Hon'ble {target_forum} has pecuniary jurisdiction to entertain this complaint.",
                f"4. Limitation (Rule CPA-LIM-01): {condonation_note}",
                "5. PRAYER: It is most respectfully prayed that this Hon'ble Commission may be pleased to direct the Opposite Party to:",
                f"   (a) Refund / pay the consideration amount of {amount_str} with interest @ [12]% p.a. from {event_date};",
                f"   (b) Pay compensation for mental agony, harassment, and deficiency in service (Total claimed: {claimed_str});",
                "   (c) Pay litigation costs of Rs [10,000]; and pass any other order deemed fit in the interest of justice.",
                "Verification: Verified at [City] on this date that the contents of the above complaint are true and correct to my knowledge. No personal data has been fabricated.",
                "Complainant Signature: _______________________ ([Your full name])",
            ],
        ),
        (
            "3. MANDATORY EVIDENCE & E-DAAKHIL FILING CHECKLIST",
            [
                "[ ] Tax Invoice / Bill / Receipt proving consideration paid (" + amount_str + ").",
                "[ ] Bank / UPI / Card statement showing debit of " + amount_str + " on " + event_date + ".",
                "[ ] Copy of Warranty Card / Brochure / Insurance or Service Contract.",
                "[ ] Copy of the Pre-Litigation Legal Notice along with Speed Post receipt / tracking & email log.",
                "[ ] Photographs / defect inspection report / customer care emails or chat transcripts.",
                "[ ] Short Synopsis, List of Dates & Events, Memo of Parties, and Notarized Verification Affidavit for e-Daakhil (https://edaakhil.nic.in).",
            ],
        ),
    ]
    return title, rule_ids, sections


def generate_document_pdf(state: ComplaintState, today_str: Optional[str] = None) -> bytes:
    """Generate PDF bytes using fpdf2 starting with %PDF."""
    title, rule_ids, sections = build_document_sections(state, today_str=today_str)
    pdf = ShikayatPDF(rule_ids=rule_ids, doc_title=title)
    pdf.add_page()

    # Document banner
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(17, 24, 39)
    pdf.multi_cell(0, 7, _ascii_safe(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(75, 85, 99)
    pdf.multi_cell(
        0,
        5,
        _ascii_safe(
            f"Statutory Rules Relied On: {', '.join(rule_ids)} | "
            "Fill all bracketed placeholders [like this] before signing or filing. Guidance only, not legal advice."
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    for heading, paragraphs in sections:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_fill_color(239, 246, 255)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(0, 8, _ascii_safe(f"  {heading}"), fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(20, 20, 20)
        for para in paragraphs:
            pdf.multi_cell(0, 5.5, _ascii_safe(para), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)
        pdf.ln(3)

    raw_out = pdf.output()
    return bytes(raw_out)


def generate_document_html(state: ComplaintState, today_str: Optional[str] = None) -> str:
    """Generate a clean, accessible HTML print view of the complaint document."""
    title, rule_ids, sections = build_document_sections(state, today_str=today_str)
    escaped_title = html.escape(title)
    escaped_rules = html.escape(", ".join(rule_ids))

    body_parts: List[str] = []
    for heading, paragraphs in sections:
        body_parts.append(f"<section class='doc-section'><h2>{html.escape(heading)}</h2>")
        for para in paragraphs:
            body_parts.append(f"<p>{html.escape(para)}</p>")
        body_parts.append("</section>")

    sections_html = "\n".join(body_parts)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escaped_title} — ShikayatSetu Print View</title>
  <style>
    body {{
      font-family: Georgia, "Times New Roman", serif;
      color: #111827;
      background: #f9fafb;
      margin: 0;
      padding: 24px;
      line-height: 1.55;
    }}
    .page {{
      max-width: 820px;
      margin: 0 auto;
      background: #ffffff;
      padding: 36px 44px;
      border: 1px solid #d1d5db;
      box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    }}
    .toolbar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      padding-bottom: 12px;
      border-bottom: 2px solid #1e3a8a;
      font-family: system-ui, sans-serif;
    }}
    .print-btn {{
      background: #1e3a8a;
      color: #ffffff;
      border: none;
      padding: 10px 18px;
      font-size: 15px;
      font-weight: 600;
      border-radius: 6px;
      cursor: pointer;
    }}
    h1 {{
      font-size: 20px;
      color: #1e3a8a;
      margin-top: 0;
    }}
    .meta-banner {{
      background: #eff6ff;
      border-left: 4px solid #1e3a8a;
      padding: 10px 14px;
      font-size: 14px;
      margin-bottom: 22px;
      font-family: system-ui, sans-serif;
    }}
    .doc-section {{
      margin-bottom: 26px;
    }}
    .doc-section h2 {{
      font-size: 15px;
      background: #f3f4f6;
      padding: 8px 12px;
      border-left: 4px solid #1e3a8a;
      color: #111827;
      font-family: system-ui, sans-serif;
    }}
    .doc-section p {{
      margin: 8px 0;
      font-size: 14.5px;
    }}
    footer {{
      margin-top: 32px;
      padding-top: 12px;
      border-top: 1px solid #9ca3af;
      font-size: 13px;
      color: #4b5563;
      text-align: center;
      font-family: system-ui, sans-serif;
    }}
    @media print {{
      body {{ background: #ffffff; padding: 0; }}
      .page {{ border: none; box-shadow: none; padding: 12px; }}
      .print-btn {{ display: none; }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <div class="toolbar">
      <strong>ShikayatSetu — Statutory Pre-Flight Document</strong>
      <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
    </div>
    <h1>{escaped_title}</h1>
    <div class="meta-banner">
      <strong>Rules Relied On:</strong> {escaped_rules}<br/>
      <em>Complete all bracketed placeholders like [Your full name] before signing or submitting.</em>
    </div>
    {sections_html}
    <footer>
      Guidance only, not legal advice | Rules Relied On: {escaped_rules} | Generated by ShikayatSetu
    </footer>
  </div>
</body>
</html>"""
