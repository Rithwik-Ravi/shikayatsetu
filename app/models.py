"""Pydantic models for ShikayatSetu state, slots, verdicts, and API contracts."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

DomainType = Literal["bank", "insurance", "consumer", "unknown"]
ReplyStatusType = Literal["none", "unsatisfactory", "satisfactory"]
VerdictStatusType = Literal["BLOCKED", "WRONG_FORUM", "TOO_LATE", "NEED_INFO", "READY"]
PhaseType = Literal["intake", "follow_up", "confirm", "complete"]


class CorrectionRecord(BaseModel):
    """Tracks a spoken self-correction within an utterance."""

    slot: str
    previous_value: Any
    corrected_value: Any
    marker: str
    transcript_excerpt: str = ""


class ComplaintState(BaseModel):
    """Full stateless complaint session slots and extraction metadata."""

    domain: DomainType = "unknown"
    amount_paid: Optional[float] = None
    amount_claimed: Optional[float] = None
    claim_amount: Optional[float] = None
    event_date: Optional[str] = None
    prior_complaint: Optional[bool] = None
    prior_complaint_date: Optional[str] = None
    reply_status: Optional[ReplyStatusType] = None
    party_name: Optional[str] = None
    reference_no: Optional[str] = None
    court_case_pending: Optional[bool] = None
    desired_forum: Optional[str] = None
    confirmed: bool = False
    awaiting: Optional[str] = None

    # Metadata for UI transparency & auditability
    confidence: Dict[str, str] = Field(default_factory=dict)
    corrections: List[CorrectionRecord] = Field(default_factory=list)
    transcripts: List[str] = Field(default_factory=list)


class RuleReason(BaseModel):
    """A statutory rule cited in a verdict."""

    rule_id: str
    text: str
    source_url: Optional[str] = None
    verified: Optional[bool] = None
    verified_on: Optional[str] = None


class Verdict(BaseModel):
    """Deterministic pre-flight verdict returned by the rules engine."""

    status: VerdictStatusType
    forum: str
    reasons: List[RuleReason] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)
    next: List[str] = Field(default_factory=list)
    earliest_filing_date: Optional[str] = None


class FactItem(BaseModel):
    """Structured representation of an extracted fact for the UI Facts card."""

    slot: str
    label: str
    value: Any
    formatted_value: str
    confidence: str
    high_stakes: bool = False
    corrected_from: Optional[Any] = None


class TurnRequest(BaseModel):
    """Request body for POST /api/turn."""

    state: Optional[ComplaintState] = None
    transcript: str = ""
    lang: str = "hi-IN"
    today: Optional[str] = None


class TurnResponse(BaseModel):
    """Response body for POST /api/turn."""

    state: ComplaintState
    facts: List[FactItem]
    verdict: Verdict
    next_question: Optional[str] = None
    readback: Optional[str] = None
    phase: PhaseType


class DocumentRequest(BaseModel):
    """Request body for POST /api/document."""

    state: ComplaintState
    today: Optional[str] = None
    format: Literal["pdf", "html"] = "pdf"
