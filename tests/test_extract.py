"""Unit tests for deterministic Hindi/English/Hinglish speech extractor (40+ parametrized cases)."""

from __future__ import annotations

import pytest

from app.extract import (
    extract_date_mentions,
    extract_turn,
    extract_yes_no,
    format_inr,
    number_to_speech_words,
    parse_single_number,
    resolve_today,
)
from app.llm_adapter import extract_with_optional_llm
from app.models import ComplaintState

FIXED_TODAY = "2026-11-29"


@pytest.mark.parametrize(
    "utterance,expected_amount,expected_conf",
    [
        # 1-5: Digits with and without commas, currency prefixes, k/lakh in English
        ("I paid 65000 for the AC", 65000.0, "high"),
        ("Amount debited was 65,000 from my account", 65000.0, "high"),
        ("Bill was Rs. 1,20,000 for the hospital", 120000.0, "high"),
        ("Bought a laptop for 65k last week", 65000.0, "high"),
        ("Paid 1.2 lakh for the bike", 120000.0, "medium"),
        # 6-13: Hindi Roman number words (hazaar/hazar/hajar, lakh, crore, sau)
        ("Maine 65 hazaar diye the", 65000.0, "medium"),
        ("50 hazar kat gaye UPI se", 50000.0, "medium"),
        ("Bees hajar ka mobile kharida", 20000.0, "medium"),
        ("Paanch sau rupaye kat gaye", 500.0, "medium"),
        ("Pachaas lakh ka flat liya", 5000000.0, "medium"),
        ("Do crore पचास लाख का घर", 25000000.0, "medium"),
        ("Ek lakh pachas hazaar ka sofa", 150000.0, "medium"),
        ("Do lakh bees hazaar diye", 220000.0, "medium"),
        # 14-19: Fractional Hindi words (dedh, dhai, saadhe, sawa, paune)
        ("Dedh lakh ka claim tha", 150000.0, "medium"),
        ("Dhai lakh rupaye jama kiye", 250000.0, "medium"),
        ("Saadhe teen lakh ka bill bana", 350000.0, "medium"),
        ("Sadhe chaar hazaar kat gaye", 4500.0, "medium"),
        ("Sawa lakh ka refund chahiye", 125000.0, "medium"),
        ("Paune do lakh diye dealer ko", 175000.0, "medium"),
        # 20-25: Devanagari words and numerals
        ("मैंने ६५,००० रुपये दिए", 65000.0, "high"),
        ("एक लाख पचास हज़ार का टीवी खरीदा", 150000.0, "medium"),
        ("डेढ़ लाख का बीमा क्लेम", 150000.0, "medium"),
        ("ढाई लाख रुपये खाते से कट गए", 250000.0, "medium"),
        ("साढ़े तीन लाख का नुकसान हुआ", 350000.0, "medium"),
        ("पैंसठ हज़ार का एसी खरीदा", 65000.0, "medium"),
        # 26-32: Self-correction patterns (last value wins)
        ("Maine 62 hazaar... nahi nahi, 65 hazaar diye", 65000.0, "medium"),
        ("40 hazaar matlab 45 hazaar kat gaye", 45000.0, "medium"),
        ("Paid 50,000 sorry 55,000 for the fridge", 55000.0, "high"),
        ("It cost 80k actually 75,000 rupees", 75000.0, "high"),
        ("30 hazaar ruko 35 hazaar ka bill tha", 35000.0, "medium"),
        ("बासठ हज़ार नहीं नहीं पैंसठ हज़ार दिए", 65000.0, "medium"),
        ("1 lakh no no 1.5 lakh was deducted", 150000.0, "medium"),
    ],
)
def test_number_and_correction_extraction(
    utterance: str, expected_amount: float, expected_conf: str
) -> None:
    val, conf = parse_single_number(utterance)
    assert val == expected_amount
    assert conf == expected_conf


@pytest.mark.parametrize(
    "utterance,expected_iso_date",
    [
        # 33-42: Relative and explicit date expressions relative to 2026-11-29
        ("Yeh 40 din pehle hua tha", "2026-10-20"),
        ("Bought it pichle mahine from shop", "2026-10-29"),
        ("Teen mahine pehle complaint ki thi", "2026-08-29"),
        ("Do saal pehle kharida tha", "2024-11-29"),
        ("Teen saal pehle liya tha", "2023-11-29"),
        ("Kal paise kat gaye", "2026-11-28"),
        ("Parso ATM se paise kate", "2026-11-27"),
        ("March mein kharida tha", "2026-03-01"),
        ("Bought the phone in March", "2026-03-01"),
        ("Happened on 12/03/2026", "2026-03-12"),
        ("मार्च में खरीदा था", "2026-03-01"),
        ("चालीस दिन पहले शिकायत की थी", "2026-10-20"),
    ],
)
def test_date_extraction(utterance: str, expected_iso_date: str) -> None:
    today = resolve_today(FIXED_TODAY)
    mentions = extract_date_mentions(utterance, today)
    assert mentions, f"No date extracted for: {utterance}"
    assert mentions[-1]["date_str"] == expected_iso_date


def test_future_month_rolls_back_to_previous_year() -> None:
    # If today is 2026-02-15, "March mein" must be 2025-03-01 (most recent March not in future)
    today = resolve_today("2026-02-15")
    mentions = extract_date_mentions("March mein AC kharida tha", today)
    assert mentions
    assert mentions[-1]["date_str"] == "2025-03-01"


@pytest.mark.parametrize(
    "utterance,expected_bool",
    [
        # 43-52: Yes/No & negation patterns
        ("Haan", True),
        ("Ha ji bilkul", True),
        ("Yes, I did", True),
        ("Complaint kar di", True),
        ("हाँ जी", True),
        ("Nahi", False),
        ("Nahin ki", False),
        ("Na, abhi nahi", False),
        ("Complaint nahi ki", False),
        ("Abhi tak kuch nahi kiya", False),
        ("नहीं की", False),
    ],
)
def test_yes_no_and_negation(utterance: str, expected_bool: bool) -> None:
    assert extract_yes_no(utterance) is expected_bool


def test_self_correction_tracks_record_and_separates_claimed_amount() -> None:
    utterance = (
        "Maine Voltas ka AC 62 hazaar... nahi nahi, 65 hazaar mein pichle mahine kharida "
        "aur mujhe 60 lakh compensation ke liye State Commission jaana hai"
    )
    state = extract_turn(None, utterance, today_str=FIXED_TODAY)
    assert state.domain == "consumer"
    assert state.party_name == "Voltas Limited"
    assert state.amount_paid == 65000.0
    assert state.amount_claimed == 6000000.0
    assert state.desired_forum == "State Commission"
    assert state.event_date == "2026-10-29"
    assert len(state.corrections) == 1
    assert state.corrections[0].slot == "amount_paid"
    assert state.corrections[0].previous_value == 62000.0
    assert state.corrections[0].corrected_value == 65000.0
    assert "nahi nahi" in state.corrections[0].marker


def test_awaiting_slot_first_parsing() -> None:
    state = ComplaintState(domain="bank", awaiting="prior_complaint")
    state = extract_turn(state, "haan", today_str=FIXED_TODAY)
    assert state.prior_complaint is True
    assert state.awaiting is None

    state.awaiting = "prior_complaint_date"
    state = extract_turn(state, "40 din pehle", today_str=FIXED_TODAY)
    assert state.prior_complaint_date == "2026-10-20"
    assert state.awaiting is None


def test_confirm_phase_readback_accept_and_correction() -> None:
    state = ComplaintState(
        domain="consumer",
        amount_paid=65000.0,
        event_date="2026-10-29",
        party_name="Voltas Limited",
        awaiting="confirm",
    )
    # Correction during confirm phase updates slot and keeps confirmed=False
    corrected = extract_turn(state, "nahi, 62 hazaar", today_str=FIXED_TODAY)
    assert corrected.confirmed is False
    assert corrected.amount_paid == 62000.0
    assert corrected.corrections[-1].previous_value == 65000.0
    assert corrected.corrections[-1].corrected_value == 62000.0

    # Haan during confirm phase sets confirmed=True
    confirmed = extract_turn(corrected, "Haan sahi hai", today_str=FIXED_TODAY)
    assert confirmed.confirmed is True
    assert confirmed.awaiting is None


def test_formatting_and_llm_adapter_graceful_fallback() -> None:
    assert format_inr(65000) == "Rs 65,000"
    assert format_inr(5000000) == "Rs 50,00,000"
    assert number_to_speech_words(65000) == "sixty-five thousand rupees"
    assert number_to_speech_words(500000) == "five lakh rupees"

    # LLM adapter must work offline without keys
    s = extract_with_optional_llm(
        None,
        "Mere SBI account se kal 25 hazaar UPI se kat gaye, abhi complaint nahi ki",
        today_str=FIXED_TODAY,
        use_cloud=True,
    )
    assert s.domain == "bank"
    assert s.amount_paid == 25000.0
    assert s.prior_complaint is False
