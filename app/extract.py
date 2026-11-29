"""Deterministic Hindi, English, and Hinglish (Roman & Devanagari) fact extractor.

No API keys or network calls are used. Parses Indian number words, self-corrections,
relative/explicit dates, yes/no answers, negation, domains, forums, and party names,
assigning a per-field confidence level ('high', 'medium', 'low').
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
import re
from typing import Any, Dict, List, Optional, Tuple

from app.models import ComplaintState, CorrectionRecord, FactItem

# Devanagari to ASCII digit translation table
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Word-to-number map covering Hindi (Roman + Devanagari) and English
UNIT_WORDS: Dict[str, float] = {
    # English
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "twenty-five": 25, "thirty": 30, "thirty-five": 35, "forty": 40, "forty-five": 45,
    "fifty": 50, "fifty-five": 55, "sixty": 60, "sixty-two": 62, "sixty-five": 65,
    "seventy": 70, "seventy-five": 75, "eighty": 80, "ninety": 90,
    # Hindi Roman
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "chaar": 4, "char": 4,
    "paanch": 5, "panch": 5, "chhah": 6, "chhe": 6, "che": 6, "chay": 6,
    "saat": 7, "sat": 7, "aath": 8, "ath": 8, "nau": 9, "das": 10, "dus": 10,
    "gyarah": 11, "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14,
    "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18, "unnis": 19,
    "bees": 20, "bis": 20, "ikkis": 21, "bais": 22, "baais": 22, "teis": 23,
    "chaubis": 24, "pachchis": 25, "pachis": 25, "pachees": 25, "chhabbis": 26,
    "sattais": 27, "atthais": 28, "untis": 29, "tees": 30, "tis": 30,
    "ikattis": 31, "battis": 32, "taintis": 33, "chauntis": 34,
    "paintis": 35, "paitis": 35, "chhattis": 36, "saintis": 37, "adtis": 38, "untalis": 39,
    "chaalis": 40, "chalis": 40, "iktalis": 41, "bayalis": 42, "taintalis": 43,
    "chawalis": 44, "paitalis": 45, "paintalis": 45, "chhiyalis": 46, "saintalis": 47,
    "adtalis": 48, "unchas": 49, "pachaas": 50, "pachas": 50,
    "ikyaavan": 51, "baavan": 52, "bawan": 52, "tirpan": 53, "chauvan": 54,
    "pachpan": 55, "chhappan": 56, "sattavan": 57, "atthavan": 58, "unsath": 59,
    "saath": 60, "sath": 60, "iksath": 61, "baasath": 62, "basath": 62,
    "tirsath": 63, "chaunsath": 64, "painsath": 65, "paisath": 65,
    "chhiyasath": 66, "sadsath": 67, "adsath": 68, "unhattar": 69,
    "sattar": 70, "ikhattar": 71, "bahattar": 72, "tihattar": 73, "chauhattar": 74,
    "pachhattar": 75, "pichattar": 75, "chhihattar": 76, "सतहत्तर": 77, "athhattar": 78, "unaasi": 79,
    "assi": 80, "ikyaasi": 81, "bayaasi": 82, "tiraasi": 83, "chauraasi": 84,
    "pachaasi": 85, "chhiyaasi": 86, "sataasi": 87, "athaasi": 88, "navaasi": 89,
    "nabbe": 90, "ikyaanve": 91, "baanve": 92, "tiraanve": 93, "chauraanve": 94,
    "pachaanve": 95, "pichanve": 95, "chhiyaanve": 96, "sataanve": 97, "athaanve": 98, "ninyaanve": 99,
    # Devanagari words
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15,
    "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19, "बीस": 20,
    "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25,
    "तीस": 30, "पैंतीस": 35, "चालीस": 40, "पैंतालीस": 45, "पचास": 50,
    "पचपन": 55, "साठ": 60, "बासठ": 62, "पैंसठ": 65, "सत्तर": 70,
    "पचहत्तर": 75, "अस्सी": 80, "पचासी": 85, "नब्बे": 90, "पचानवे": 95,
}

SPECIAL_FRACTIONS: Dict[str, float] = {
    "dedh": 1.5, "derh": 1.5, "डेढ़": 1.5, "डेढ": 1.5,
    "dhai": 2.5, "dhaai": 2.5, "adhai": 2.5, "ढाई": 2.5,
}

HALF_PREFIXES = {"saadhe", "sadhe", "sade", "साढ़े", "साढे"}
QUARTER_PLUS_PREFIXES = {"sawa", "sava", "सवा"}
QUARTER_MINUS_PREFIXES = {"paune", "पाउने", "पौने"}

MULTIPLIERS: Dict[str, float] = {
    "sau": 100.0, "hundred": 100.0, "सौ": 100.0,
    "hazaar": 1_000.0, "hazar": 1_000.0, "hajar": 1_000.0, "hajaar": 1_000.0,
    "thousand": 1_000.0, "k": 1_000.0, "हज़ार": 1_000.0, "हजार": 1_000.0,
    "lakh": 100_000.0, "lac": 100_000.0, "lakhs": 100_000.0, "lacs": 100_000.0,
    "लाख": 100_000.0,
    "crore": 10_000_000.0, "crores": 10_000_000.0, "cr": 10_000_000.0,
    "करोड़": 10_000_000.0, "करोड": 10_000_000.0,
}

MONTH_MAP: Dict[str, int] = {
    "january": 1, "jan": 1, "जनवरी": 1,
    "february": 2, "feb": 2, "फरवरी": 2, "फ़रवरी": 2,
    "march": 3, "mar": 3, "मार्च": 3,
    "april": 4, "apr": 4, "अप्रैल": 4,
    "may": 5, "मई": 5,
    "june": 6, "jun": 6, "जून": 6,
    "july": 7, "jul": 7, "जुलाई": 7,
    "august": 8, "aug": 8, "अगस्त": 8,
    "september": 9, "sep": 9, "sept": 9, "सितंबर": 9, "सितम्बर": 9,
    "october": 10, "oct": 10, "अक्टूबर": 10,
    "november": 11, "nov": 11, "नवंबर": 11, "नवम्बर": 11,
    "december": 12, "dec": 12, "दिसंबर": 12, "दिसम्बर": 12,
}

CORRECTION_MARKERS = [
    "nahi nahi",
    "nahin nahin",
    "नहीं नहीं",
    "नही नही",
    "no no",
    "mera matlab",
    "i mean",
    "matlab",
    "मतलब",
    "actually",
    "sorry",
    "सॉरी",
    "माफ करना",
    "ruko ruko",
    "ruko",
    "रुको",
    "wait",
    "galat बोल दिया",
    "nahi,",
    "nahin,",
]

KNOWN_PARTIES: List[Tuple[str, str, str]] = [
    # (pattern, canonical_name, implied_domain)
    (r"\bstate bank of india\b|\bsbi\b|एसबीआई|स्टेट बैंक", "State Bank of India (SBI)", "bank"),
    (r"\bhdfc ergo\b|एचडीएफसी अर्गो", "HDFC ERGO General Insurance", "insurance"),
    (r"\bicici lombard\b|आईसीआईसीआई लोम्बार्ड", "ICICI Lombard General Insurance", "insurance"),
    (r"\bicici prudential\b", "ICICI Prudential Life Insurance", "insurance"),
    (r"\bhdfc life\b", "HDFC Life Insurance", "insurance"),
    (r"\bsbi life\b", "SBI Life Insurance", "insurance"),
    (r"\bmax life\b", "Max Life Insurance", "insurance"),
    (r"\bniva bupa\b|\bmax bupa\b", "Niva Bupa Health Insurance", "insurance"),
    (r"\bstar health\b|स्टार हेल्थ", "Star Health and Allied Insurance", "insurance"),
    (r"\bbajaj allianz\b|बजाज आलियांज", "Bajaj Allianz Insurance", "insurance"),
    (r"\btata aig\b|टाटा एआईजी", "Tata AIG General Insurance", "insurance"),
    (r"\bcare health\b|\breligare\b", "Care Health Insurance", "insurance"),
    (r"\blic\b|\blife insurance corporation\b|एलआईसी", "Life Insurance Corporation of India (LIC)", "insurance"),
    (r"\bnew india assurance\b", "New India Assurance", "insurance"),
    (r"\bunited india insurance\b", "United India Insurance", "insurance"),
    (r"\bhdfc bank\b|\bhdfc\b|एचडीएफसी", "HDFC Bank", "bank"),
    (r"\bicici bank\b|\bicici\b|आईसीआईसीआई", "ICICI Bank", "bank"),
    (r"\baxis bank\b|\baxis\b|एक्सिस बैंक", "Axis Bank", "bank"),
    (r"\bkotak mahindra\b|\bkotak bank\b|\bkotak\b|कोटक", "Kotak Mahindra Bank", "bank"),
    (r"\bpunjab national bank\b|\bpnb\b|पीएनबी", "Punjab National Bank (PNB)", "bank"),
    (r"\bbank of baroda\b|\bbob\b|बैंक ऑफ बड़ौदा", "Bank of Baroda", "bank"),
    (r"\bcanara bank\b|केनरा बैंक", "Canara Bank", "bank"),
    (r"\bunion bank\b", "Union Bank of India", "bank"),
    (r"\bindusind bank\b|\bindusind\b", "IndusInd Bank", "bank"),
    (r"\byes bank\b", "Yes Bank", "bank"),
    (r"\bidfc first\b|\bidfc\b", "IDFC FIRST Bank", "bank"),
    (r"\bpaytm\b|पेटीएम", "Paytm Payments Bank / Paytm", "bank"),
    (r"\bphonepe\b|फोनपे", "PhonePe", "bank"),
    (r"\bgpay\b|\bgoogle pay\b|गूगल पे", "Google Pay", "bank"),
    (r"\bflipkart\b|फ्लिपकार्ट", "Flipkart", "consumer"),
    (r"\bamazon\b|अमेज़न|अमेजन", "Amazon India", "consumer"),
    (r"\bcroma\b|क्रोमा", "Croma Electronics", "consumer"),
    (r"\breliance digital\b|रिलायंस डिजिटल", "Reliance Digital", "consumer"),
    (r"\bvoltas\b|वोल्टास", "Voltas Limited", "consumer"),
    (r"\bdaikin\b|डाइकिन", "Daikin Airconditioning India", "consumer"),
    (r"\bblue star\b|ब्लू स्टार", "Blue Star Limited", "consumer"),
    (r"\blg electronics\b|\blg\b|एलजी", "LG Electronics India", "consumer"),
    (r"\bsamsung\b|सैमसंग", "Samsung India Electronics", "consumer"),
    (r"\bsony\b|सोनी", "Sony India", "consumer"),
    (r"\bapple\b|एप्पल", "Apple India", "consumer"),
    (r"\boneplus\b|वनप्लस", "OnePlus India", "consumer"),
    (r"\bxiaomi\b|\bmi\b|शाओमी", "Xiaomi India", "consumer"),
    (r"\bwhirlpool\b", "Whirlpool of India", "consumer"),
    (r"\bgodrej\b", "Godrej Appliances", "consumer"),
    (r"\bhaier\b", "Haier Appliances India", "consumer"),
    (r"\bmaruti suzuki\b|\bmaruti\b", "Maruti Suzuki India", "consumer"),
    (r"\bhyundai\b", "Hyundai Motor India", "consumer"),
    (r"\btata motors\b", "Tata Motors", "consumer"),
    (r"\bola electric\b|\bola\b", "Ola Electric", "consumer"),
    (r"\bindigo\b", "IndiGo Airlines", "consumer"),
    (r"\bair india\b", "Air India", "consumer"),
    (r"\bzomato\b", "Zomato", "consumer"),
    (r"\bswiggy\b", "Swiggy", "consumer"),
]


def normalize_text(text: str) -> str:
    """Normalize Devanagari numerals and whitespace while keeping case for party detection."""
    translated = text.translate(DEVANAGARI_DIGITS)
    return re.sub(r"\s+", " ", translated).strip()


def resolve_today(today_str: Optional[str] = None) -> date:
    """Parse ISO YYYY-MM-DD today parameter or default to current local date."""
    if today_str:
        try:
            return datetime.strptime(today_str.strip()[:10], "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today()


def subtract_months(ref: date, months: int) -> date:
    """Subtract an exact number of calendar months from a reference date."""
    year = ref.year
    month = ref.month - months
    while month <= 0:
        month += 12
        year -= 1
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(ref.day, max_day))


def subtract_years(ref: date, years: int) -> date:
    """Subtract exact calendar years from a reference date (handling Feb 29)."""
    target_year = ref.year - years
    max_day = calendar.monthrange(target_year, ref.month)[1]
    return date(target_year, ref.month, min(ref.day, max_day))


def _mask_dates_for_number_extraction(text: str) -> str:
    """Replace explicit dates and relative time-ago phrases with placeholders so date digits aren't parsed as amounts."""
    masked = text
    # Mask YYYY-MM-DD and DD/MM/YYYY
    masked = re.sub(r"\b(?:20\d{2}|19\d{2})[-/.](?:0?[1-9]|1[0-2])[-/.](?:0?[1-9]|[12]\d|3[01])\b", " [DATE] ", masked)
    masked = re.sub(r"\b(?:0?[1-9]|[12]\d|3[01])[/-](?:0?[1-9]|1[0-2])[/-](?:20\d{2}|19\d{2})\b", " [DATE] ", masked)

    month_pattern = "|".join(re.escape(k) for k in sorted(MONTH_MAP.keys(), key=len, reverse=True))
    masked = re.sub(
        rf"\b(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\s+(?:{month_pattern})(?:[,\s]+(?:20\d{{2}}|19\d{{2}}))?\b",
        " [DATE] ",
        masked,
        flags=re.IGNORECASE,
    )
    masked = re.sub(
        rf"\b(?:{month_pattern})\s+(?:20\d{{2}}|19\d{{2}})\b",
        " [DATE] ",
        masked,
        flags=re.IGNORECASE,
    )

    # Mask "<number> din/days/mahine/months/saal/years/hafte/weeks"
    rel_unit_pattern = (
        r"(?:din|days|day|दिन|hafte|hafta|weeks|week|हफ्ते|"
        r"mahine|mahina|months|month|महीने|महीना|"
        r"saal|sal|years|year|साल|वर्ष)"
    )
    num_tokens_all = (
        list(SPECIAL_FRACTIONS.keys())
        + list(HALF_PREFIXES)
        + sorted(UNIT_WORDS.keys(), key=len, reverse=True)
    )
    num_word_regex = "|".join(re.escape(w) for w in num_tokens_all)
    masked = re.sub(
        rf"(?:\d+(?:\.\d+)?|(?:{num_word_regex})(?:\s+(?:{num_word_regex}))?)\s+{rel_unit_pattern}\b",
        " [TIME] ",
        masked,
        flags=re.IGNORECASE,
    )
    return masked


def _tokenize_for_numbers(text: str) -> List[str]:
    """Tokenize lowercased text for Indian number parsing."""
    cleaned = _mask_dates_for_number_extraction(text.lower())
    # Separate attached 'k' suffix like 65k -> 65 k
    cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*k\b", r"\1 k", cleaned)
    # Strip currency symbols and commas inside digits
    cleaned = re.sub(r"(?:₹|rs\.?|inr|rupees|rupaye|rupye|रुपये|रुपए)\b\.?\s*", " ", cleaned)
    cleaned = re.sub(r"(\d),(\d)", r"\1\2", cleaned)
    cleaned = re.sub(r"(\d),(\d)", r"\1\2", cleaned)
    tokens = re.findall(r"\d+(?:\.\d+)?|[^\s,.;:!?()\[\]\"'/\\]+", cleaned)
    return tokens


def extract_number_spans(text: str) -> List[Dict[str, Any]]:
    """Extract all number expressions (digits, words, compound lakh/hazaar, fractions).

    Returns list of dicts: {value, confidence, raw, token_index, context_window}
    """
    norm = normalize_text(text)
    tokens = _tokenize_for_numbers(norm)
    results: List[Dict[str, Any]] = []

    # Skip tokens that are part of explicit dates (e.g. 12/03/2026 or 2026-03-12) or time units
    TIME_FOLLOWERS = {
        "din", "days", "day", "दिन",
        "mahine", "mahina", "month", "months", "महीने", "महीना",
        "saal", "sal", "year", "years", "साल", "वर्ष",
        "hafte", "hafta", "week", "weeks", "हफ्ते",
        "ghante", "hours", "hour", "बजे",
        "tarikh", "tareekh", "तारीख",
    }
    MONTH_NAMES_SET = set(MONTH_MAP.keys())

    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        start_i = i
        used_words = False
        has_digits = False

        # Check if this token starts a number sequence
        if (
            re.fullmatch(r"\d+(?:\.\d+)?", tok)
            or tok in UNIT_WORDS
            or tok in SPECIAL_FRACTIONS
            or tok in HALF_PREFIXES
            or tok in QUARTER_PLUS_PREFIXES
            or tok in QUARTER_MINUS_PREFIXES
        ):
            total = 0.0
            current = 0.0
            consumed = 0

            while i < n:
                t = tokens[i]
                if t in HALF_PREFIXES:
                    # e.g. "saadhe teen lakh" -> (3 + 0.5)
                    if i + 1 < n and (tokens[i + 1] in UNIT_WORDS or re.fullmatch(r"\d+(?:\.\d+)?", tokens[i + 1])):
                        nxt = tokens[i + 1]
                        base = float(nxt) if re.fullmatch(r"\d+(?:\.\d+)?", nxt) else UNIT_WORDS[nxt]
                        current += base + 0.5
                        used_words = True
                        i += 2
                        consumed += 2
                        continue
                    break

                if t in QUARTER_PLUS_PREFIXES:
                    # "sawa lakh" (1.25 lakh) or "sawa do lakh" (2.25 lakh)
                    used_words = True
                    if i + 1 < n and (tokens[i + 1] in UNIT_WORDS or re.fullmatch(r"\d+(?:\.\d+)?", tokens[i + 1])):
                        nxt = tokens[i + 1]
                        base = float(nxt) if re.fullmatch(r"\d+(?:\.\d+)?", nxt) else UNIT_WORDS[nxt]
                        current += base + 0.25
                        i += 2
                        consumed += 2
                        continue
                    elif i + 1 < n and tokens[i + 1] in MULTIPLIERS:
                        current += 1.25
                        i += 1
                        consumed += 1
                        continue
                    break

                if t in QUARTER_MINUS_PREFIXES:
                    # "paune do lakh" (1.75 lakh) or "paune lakh" (0.75 lakh)
                    used_words = True
                    if i + 1 < n and (tokens[i + 1] in UNIT_WORDS or re.fullmatch(r"\d+(?:\.\d+)?", tokens[i + 1])):
                        nxt = tokens[i + 1]
                        base = float(nxt) if re.fullmatch(r"\d+(?:\.\d+)?", nxt) else UNIT_WORDS[nxt]
                        current += max(0.0, base - 0.25)
                        i += 2
                        consumed += 2
                        continue
                    elif i + 1 < n and tokens[i + 1] in MULTIPLIERS:
                        current += 0.75
                        i += 1
                        consumed += 1
                        continue
                    break

                if t in SPECIAL_FRACTIONS:
                    current += SPECIAL_FRACTIONS[t]
                    used_words = True
                    i += 1
                    consumed += 1
                    continue

                if re.fullmatch(r"\d+(?:\.\d+)?", t):
                    val = float(t)
                    # If we already accumulated a value without multiplier and hit another plain digit, stop this span
                    if current > 0:
                        break
                    current += val
                    has_digits = True
                    i += 1
                    consumed += 1
                    continue

                if t in UNIT_WORDS:
                    val = UNIT_WORDS[t]
                    current += val
                    used_words = True
                    i += 1
                    consumed += 1
                    continue

                if t in MULTIPLIERS and (current > 0 or total > 0 or consumed > 0):
                    mult = MULTIPLIERS[t]
                    if t != "k":
                        used_words = True
                    if current == 0:
                        current = 1.0
                    total += current * mult
                    current = 0.0
                    i += 1
                    consumed += 1
                    # Continue if next token continues a compound Indian number (e.g. "ek lakh pachas hazaar")
                    if i < n and (
                        tokens[i] in UNIT_WORDS
                        or re.fullmatch(r"\d+(?:\.\d+)?", tokens[i])
                        or tokens[i] in SPECIAL_FRACTIONS
                        or tokens[i] in HALF_PREFIXES
                    ):
                        continue
                    break

                break

            final_val = total + current
            if consumed > 0 and final_val > 0:
                next_tok = tokens[i] if i < n else ""
                prev_tok = tokens[start_i - 1] if start_i > 0 else ""

                # Filter out date/time expressions ("40 din", "2 saal", "15 march", "2025")
                if next_tok in TIME_FOLLOWERS or next_tok in MONTH_NAMES_SET or prev_tok in MONTH_NAMES_SET:
                    continue
                # Filter out standalone 4-digit year after "mein"/"in"
                if 1990 <= final_val <= 2035 and (next_tok in {"mein", "me", "में"} or prev_tok in {"in", "year", "साल"}):
                    continue

                confidence = "high" if (has_digits and not used_words) else "medium"
                context_before = " ".join(tokens[max(0, start_i - 5):start_i])
                context_after = " ".join(tokens[i:min(n, i + 6)])
                raw_span = " ".join(tokens[start_i:i])
                results.append(
                    {
                        "value": round(final_val, 2),
                        "confidence": confidence,
                        "raw": raw_span,
                        "start_token": start_i,
                        "end_token": i,
                        "context_before": context_before,
                        "context_after": context_after,
                    }
                )
                continue

        i += 1

    return results


def parse_single_number(text: str) -> Tuple[Optional[float], str]:
    """Parse a single number from text, applying self-correction (last value wins)."""
    spans = extract_number_spans(text)
    if not spans:
        return None, "low"
    last = spans[-1]
    return last["value"], last["confidence"]


def extract_date_mentions(text: str, today: date) -> List[Dict[str, Any]]:
    """Extract all relative and explicit dates from text relative to `today`.

    Returns list of dicts: {date_str, confidence, raw, role, position}
    where role is 'prior_complaint_date', 'event_date', or 'unspecified'.
    """
    norm = normalize_text(text)
    lower = norm.lower()
    mentions: List[Dict[str, Any]] = []

    def _classify_date_role(pos: int, end_pos: int) -> str:
        window_start = max(0, pos - 55)
        window_end = min(len(lower), end_pos + 55)
        ctx = lower[window_start:window_end]
        complaint_cues = [
            "complaint", "complained", "shikayat", "शिकायत",
            "wrote", "written", "likha", "लिखा", "bheja", "भेजा",
            "email", "mail", "grievance", "escalat", "insurer ko", "bank ko",
            "reject", "rejected", "repudiat", "रिजेक्ट", "जवाब", "reply",
        ]
        if any(cue in ctx for cue in complaint_cues):
            return "prior_complaint_date"
        return "unspecified"

    # 1. Explicit ISO date: YYYY-MM-DD
    for m in re.finditer(r"\b(20\d{2}|19\d{2})[-/.](0?[1-9]|1[0-2])[-/.](0?[1-9]|[12]\d|3[01])\b", lower):
        yr, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            d = date(yr, mo, dy)
            mentions.append({
                "date_str": d.isoformat(),
                "confidence": "high",
                "raw": m.group(0),
                "role": _classify_date_role(m.start(), m.end()),
                "position": m.start(),
            })
        except ValueError:
            pass

    # 2. Explicit Indian date: DD/MM/YYYY or DD-MM-YYYY
    for m in re.finditer(r"\b(0?[1-9]|[12]\d|3[01])[/-](0?[1-9]|1[0-2])[/-](20\d{2}|19\d{2})\b", lower):
        dy, mo, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            d = date(yr, mo, dy)
            mentions.append({
                "date_str": d.isoformat(),
                "confidence": "high",
                "raw": m.group(0),
                "role": _classify_date_role(m.start(), m.end()),
                "position": m.start(),
            })
        except ValueError:
            pass

    # 3. Explicit Day Month Year (e.g. "15 March 2025" or "12 Oct 2026")
    month_pattern = "|".join(re.escape(k) for k in sorted(MONTH_MAP.keys(), key=len, reverse=True))
    for m in re.finditer(rf"\b(0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\s+({month_pattern})[,\s]+(20\d{{2}}|19\d{{2}})\b", lower):
        dy = int(m.group(1))
        mo = MONTH_MAP[m.group(2)]
        yr = int(m.group(3))
        try:
            d = date(yr, mo, dy)
            mentions.append({
                "date_str": d.isoformat(),
                "confidence": "high",
                "raw": m.group(0),
                "role": _classify_date_role(m.start(), m.end()),
                "position": m.start(),
            })
        except ValueError:
            pass

    # 4. Relative days/weeks/months/years: "<number> din/mahine/saal/hafte pehle/ago"
    rel_unit_pattern = (
        r"(din|days|day|दिन|hafte|hafta|weeks|week|हफ्ते|"
        r"mahine|mahina|months|month|महीने|महीना|"
        r"saal|sal|years|year|साल|वर्ष)"
    )
    rel_dir_pattern = r"(pehle|pahle|ago|before|back|पहले|पूर्व|old|purana|पुराना)"

    # Build number prefix pattern supporting digits, fractions, and Hindi/English number words
    num_tokens_all = (
        list(SPECIAL_FRACTIONS.keys())
        + list(HALF_PREFIXES)
        + sorted(UNIT_WORDS.keys(), key=len, reverse=True)
    )
    num_word_regex = "|".join(re.escape(w) for w in num_tokens_all)
    full_rel_regex = rf"((?:\d+(?:\.\d+)?|(?:{num_word_regex})(?:\s+(?:{num_word_regex}))?))\s+{rel_unit_pattern}\s+{rel_dir_pattern}"

    for m in re.finditer(full_rel_regex, lower):
        num_str = m.group(1).strip()
        unit_str = m.group(2).strip()
        qty = _parse_quantity_token(num_str)
        if qty is not None and qty > 0:
            d = _compute_relative_date(today, qty, unit_str)
            mentions.append({
                "date_str": d.isoformat(),
                "confidence": "medium",
                "raw": m.group(0),
                "role": _classify_date_role(m.start(), m.end()),
                "position": m.start(),
            })

    # Also support "over 30 days ago" / "more than 2 years ago" / "3 साल से ज़्यादा"
    for m in re.finditer(
        rf"(?:over|more than|around|about|lagbhag|करीब)\s+(\d+(?:\.\d+)?|{num_word_regex})\s+{rel_unit_pattern}(?:\s+{rel_dir_pattern})?",
        lower,
    ):
        qty = _parse_quantity_token(m.group(1).strip())
        unit_str = m.group(2).strip()
        if qty is not None and qty > 0:
            # "over 30 days ago" -> add a small buffer (e.g. +5 days / +1 month) if exact boundary
            extra_days = 5 if unit_str in {"din", "days", "day", "दिन"} else (30 if "year" in unit_str or "saal" in unit_str or "साल" in unit_str else 0)
            d = _compute_relative_date(today, qty, unit_str) - timedelta(days=extra_days)
            mentions.append({
                "date_str": d.isoformat(),
                "confidence": "medium",
                "raw": m.group(0),
                "role": _classify_date_role(m.start(), m.end()),
                "position": m.start(),
            })

    # 5. Fixed relative expressions: "pichle mahine", "last month", "pichle saal", "last year", "kal", "parso", "aaj"
    fixed_patterns: List[Tuple[str, date]] = [
        (r"(?:^|\s)(pichle mahine|pichhle mahine|last month|पिछले महीने)(?=$|[\s,.!?])", subtract_months(today, 1)),
        (r"(?:^|\s)(pichle saal|pichhle saal|last year|पिछले साल)(?=$|[\s,.!?])", subtract_years(today, 1)),
        (r"(?:^|\s)(pichle hafte|last week|पिछले हफ्ते)(?=$|[\s,.!?])", today - timedelta(days=7)),
        (r"(?:^|\s)(parso|parson|day before yesterday|परसों)(?=$|[\s,.!?])", today - timedelta(days=2)),
        (r"(?:^|\s)(kal|yesterday|कल)(?=$|[\s,.!?])", today - timedelta(days=1)),
        (r"(?:^|\s)(aaj|today|आज)(?=$|[\s,.!?])", today),
    ]
    for pat, resolved_date in fixed_patterns:
        for m in re.finditer(pat, lower):
            mentions.append({
                "date_str": resolved_date.isoformat(),
                "confidence": "medium",
                "raw": m.group(1),
                "role": _classify_date_role(m.start(), m.end()),
                "position": m.start(),
            })

    # 6. Month name with "mein" or "in": e.g. "March mein", "in March", "March 2024 mein", "मार्च में"
    for m in re.finditer(
        rf"(?:(?:^|\s)in\s+({month_pattern})(?:\s+(20\d{{2}}|19\d{{2}}))?(?=$|[\s,.!?])|(?:^|\s)({month_pattern})(?:\s+(20\d{{2}}|19\d{{2}}))?\s+(?:mein|me|में)(?=$|[\s,.!?]))",
        lower,
    ):
        m_name = m.group(1) or m.group(3)
        yr_str = m.group(2) or m.group(4)
        mo = MONTH_MAP[m_name]
        if yr_str:
            yr = int(yr_str)
            d = date(yr, mo, 1)
        else:
            # Most recent month that is not in the future relative to today
            candidate = date(today.year, mo, 1)
            if candidate > today:
                candidate = date(today.year - 1, mo, 1)
            d = candidate
        mentions.append({
            "date_str": d.isoformat(),
            "confidence": "medium",
            "raw": m.group(0),
            "role": _classify_date_role(m.start(), m.end()),
            "position": m.start(),
        })

    # Sort by position in transcript so self-corrections and sequence order are preserved
    mentions.sort(key=lambda item: item["position"])
    return mentions


def _parse_quantity_token(num_str: str) -> Optional[float]:
    """Convert a short numeric token or Hindi/English number phrase into a float."""
    if re.fullmatch(r"\d+(?:\.\d+)?", num_str):
        return float(num_str)
    if num_str in SPECIAL_FRACTIONS:
        return SPECIAL_FRACTIONS[num_str]
    if num_str in UNIT_WORDS:
        return UNIT_WORDS[num_str]
    parts = num_str.split()
    if len(parts) == 2 and parts[0] in HALF_PREFIXES:
        base = float(parts[1]) if re.fullmatch(r"\d+(?:\.\d+)?", parts[1]) else UNIT_WORDS.get(parts[1], 0.0)
        return base + 0.5 if base else None
    if len(parts) == 2 and parts[0] in UNIT_WORDS and parts[1] in UNIT_WORDS:
        return UNIT_WORDS[parts[0]] + UNIT_WORDS[parts[1]]
    return None


def _compute_relative_date(today: date, qty: float, unit_str: str) -> date:
    """Compute a date prior to `today` given quantity and unit."""
    if unit_str in {"din", "days", "day", "दिन"}:
        return today - timedelta(days=int(round(qty)))
    if unit_str in {"hafte", "hafta", "weeks", "week", "हफ्ते"}:
        return today - timedelta(days=int(round(qty * 7)))
    if unit_str in {"mahine", "mahina", "months", "month", "महीने", "महीना"}:
        if qty == int(qty):
            return subtract_months(today, int(qty))
        return today - timedelta(days=int(round(qty * 30)))
    if unit_str in {"saal", "sal", "years", "year", "साल", "वर्ष"}:
        if qty == int(qty):
            return subtract_years(today, int(qty))
        months = int(round(qty * 12))
        return subtract_months(today, months)
    return today


def extract_yes_no(text: str) -> Optional[bool]:
    """Detect affirmative or negative response in Hindi, English, or Hinglish.

    If a self-correction occurs (e.g. 'haan... nahi nahi, abhi nahi ki'), the last value wins.
    """
    norm = normalize_text(text).lower()

    # Check explicit negative complaint phrases first
    neg_phrases = [
        r"\b(complaint|shikayat|शिकायत)\s+(nahi|nahin|ना|नहीं)\s+(ki|kiya|करी|की)\b",
        r"\b(nahi|nahin|नहीं)\s+(ki|kiya|की|किया)\b",
        r"\babhi\s+tak\s+kuch\s+nahi\s+kiya\b",
        r"\babhi\s+(tak\s+)?(complaint\s+)?nahi\b",
        r"\bno\s+prior\s+complaint\b",
        r"\bdid\s+not\s+complain\b",
        r"\bhaven'?t\s+complained\b",
        r"\bnot\s+complained\b",
        r"\bno\s+court\s+case\b",
        r"\bkoi\s+(court\s+)?case\s+nahi\b",
    ]
    pos_phrases = [
        r"\b(complaint|shikayat|शिकायत)\s+(kar\s+di|kar\s+diya|ki\s+thi|kiya\s+tha|कर\s+दी|की\s+थी)\b",
        r"\bkar\s+(di|diya|chuka|chuki)\b",
        r"\balready\s+(complained|written|filed)\b",
        r"\bwrote\s+to\b",
        r"\bwritten\s+to\b",
    ]

    matches: List[Tuple[int, bool]] = []
    for pat in neg_phrases:
        for m in re.finditer(pat, norm):
            matches.append((m.end(), False))
    for pat in pos_phrases:
        for m in re.finditer(pat, norm):
            matches.append((m.end(), True))

    # Standalone yes/no tokens
    yes_tokens = r"\b(haan|ha|han|haanji|ji|yes|yep|yeah|sahi|bilkul|correct)\b|हाँ|हां|जी|बिल्कुल"
    no_tokens = r"\b(nahi|nahin|na|no|nope|never)\b|नहीं|नही|ना"

    for m in re.finditer(yes_tokens, norm):
        matches.append((m.end(), True))
    for m in re.finditer(no_tokens, norm):
        matches.append((m.end(), False))

    if not matches:
        return None
    matches.sort(key=lambda pair: pair[0])
    return matches[-1][1]


def detect_domain(text: str) -> Optional[str]:
    """Detect complaint domain ('bank', 'insurance', 'consumer') from keywords."""
    lower = normalize_text(text).lower()

    insurance_kw = [
        r"\binsurance\b", r"\binsurer\b", r"\bpolicy\b", r"\bpremium\b",
        r"\bclaim\s+reject", r"\bmediclaim\b", r"\bhealth\s+claim\b",
        r"\bsum\s+insured\b", r"\bhospital\s+bill\b", r"\bbima\b", r"\bbeema\b",
        r"\blic\b", r"\bstar\s+health\b", r"\bhdfc\s+ergo\b", r"\bicici\s+lombard\b",
        r"\bbajaj\s+allianz\b", r"\bniva\s+bupa\b", r"\btata\s+aig\b",
        r"बीमा", r"पॉलिसी", r"प्रीमियम", r"क्लेम\s+रिजेक्ट", r"मेडिक्लेम",
    ]
    bank_kw = [
        r"\bbank\b", r"\bsbi\b", r"\bhdfc\b", r"\bicici\b", r"\baxis\b",
        r"\bkotak\b", r"\bpnb\b", r"\bcanara\b", r"\bbob\b", r"\bupi\b",
        r"paise\s+kat\s+gaye", r"paisa\s+kat\s+gaya", r"\batm\b",
        r"\bcredit\s+card\b", r"\bdebit\s+card\b", r"\bcard\b", r"\baccount\b",
        r"\bneft\b", r"\bimps\b", r"\brtgs\b", r"\bnetbanking\b", r"\bunauthorised\s+debit\b",
        r"\bdeducted\b", r"\bdebited\b",
        r"बैंक", r"यूपीआई", r"पैसे\s+कट\s+गए", r"एटीएम", r"खाता", r"अकाउंट",
    ]
    consumer_kw = [
        r"\bkharida\b", r"\bkhareeda\b", r"\bkharidi\b", r"\bbought\b", r"\bpurchased\b",
        r"\brefund\b", r"\brepair\b", r"\bdelivery\b", r"\bcompany\b", r"\bseller\b",
        r"\bwarranty\b", r"\bdefective\b", r"\bkharab\b", r"\bac\b", r"\bair\s+conditioner\b",
        r"\bfridge\b", r"\brefrigerator\b", r"\blaptop\b", r"\bmobile\b", r"\bphone\b",
        r"\bwashing\s+machine\b", r"\btv\b", r"\btelevision\b", r"\bflipkart\b", r"\bamazon\b",
        r"\bdealer\b", r"\bshopkeeper\b", r"\bproduct\b", r"\bappliance\b",
        r"खरीदा", r"खरीदी", r"रिफंड", r"रिपेयर", r"डिलीवरी", r"कंपनी", r"सेलर", r"वारंटी", r"खराब",
    ]

    scores = {"insurance": 0, "bank": 0, "consumer": 0}
    for pat in insurance_kw:
        if re.search(pat, lower):
            scores["insurance"] += 2
    for pat in bank_kw:
        if re.search(pat, lower):
            scores["bank"] += 2
    for pat in consumer_kw:
        if re.search(pat, lower):
            scores["consumer"] += 2

    # Additional check for plain "claim" if insurance vs consumer
    if re.search(r"\bclaim\b|क्लेम", lower) and scores["consumer"] == 0:
        scores["insurance"] += 1

    best_domain, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_domain if best_score > 0 else None


def detect_desired_forum(text: str) -> Optional[str]:
    """Detect user's desired forum from transcript."""
    lower = normalize_text(text).lower()
    patterns: List[Tuple[str, str]] = [
        (r"\bnational\s+(?:consumer\s+)?commission\b|\bncdrc\b|राष्ट्रीय\s+आयोग|नेशनल\s+कमीशन", "National Commission"),
        (r"\bstate\s+(?:consumer\s+)?commission\b|\bscdrc\b|राज्य\s+आयोग|स्टेट\s+कमीशन", "State Commission"),
        (
            r"\bdistrict\s+(?:consumer\s+)?(?:commission|forum)\b|\bdcdrc\b|\bconsumer\s+(?:court|forum|commission)\b|जिला\s+आयोग|कंज्यूमर\s+कोर्ट|उपभोक्ता\s+अदालत",
            "District Commission",
        ),
        (r"\b(?:rbi\s+|banking\s+|insurance\s+)?ombudsman\b|लोकपाल|ओम्बड्समैन", "Ombudsman"),
    ]
    matches: List[Tuple[int, str]] = []
    for pat, canonical in patterns:
        for m in re.finditer(pat, lower):
            matches.append((m.end(), canonical))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0])
    return matches[-1][1]


def detect_party_name(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Detect party/company/bank/insurer name and any implied domain."""
    norm = normalize_text(text)
    lower = norm.lower()
    found_party: Optional[str] = None
    implied_domain: Optional[str] = None
    last_pos = -1

    for pat, canonical, dom in KNOWN_PARTIES:
        for m in re.finditer(pat, lower):
            if m.end() > last_pos:
                last_pos = m.end()
                found_party = canonical
                implied_domain = dom

    if found_party:
        return found_party, implied_domain

    # Fallback pattern for custom seller/company/bank names e.g. "from CoolAir Electronics"
    custom_patterns = [
        r"(?:from|against|seller is|company is|insurer is|bank is)\s+([A-Z][A-Za-z0-9&\s]{2,30}?)(?:\s+(?:for|on|in|and|which|who|two|three|last|\d)|[,.!?]|$)",
        r"([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){0,2}\s+(?:Bank|Insurance|Electronics|Motors|Appliances|Airlines|Store|Mart|Builders|Developers|Hospital|Finserv|Finance))\b",
    ]
    for pat in custom_patterns:
        m = re.search(pat, norm)
        if m:
            candidate = m.group(1).strip()
            if candidate.lower() not in {"state commission", "district commission", "national commission", "consumer court"}:
                return candidate, None

    return None, None


def detect_prior_complaint_and_reply(text: str) -> Tuple[Optional[bool], Optional[str]]:
    """Detect prior_complaint boolean and reply_status from free-form utterance."""
    lower = normalize_text(text).lower()
    prior: Optional[bool] = None
    reply: Optional[str] = None

    neg_patterns = [
        r"\b(?:no\s+prior\s+complaint|did\s+not\s+complain|haven'?t\s+complained|never\s+complained|not\s+complained|without\s+complaining)\b",
        r"\b(?:complaint|shikayat|शिकायत)\s+(?:abhi\s+tak\s+)?(?:nahi|nahin|ना|नहीं)\s+(?:ki|kiya|करी|की)\b",
        r"\babhi\s+tak\s+(?:kuch\s+|koi\s+complaint\s+|शिकायत\s+)?(?:nahi|nahin|नहीं)\s+(?:ki|kiya|की|किया)\b",
        r"\b(?:bank|insurer|company)\s+ko\s+(?:abhi\s+tak\s+)?(?:nahi|nahin|नहीं)\s+(?:likha|bola|bataya)\b",
        r"\bseedha\s+yahan\b|सीधे\s+यहाँ|शिकायत\s+नहीं\s+की",
    ]
    pos_patterns = [
        r"\b(?:already\s+complained|complained\s+to|written\s+to|wrote\s+to|filed\s+a\s+complaint\s+with|sent\s+a\s+complaint|sent\s+a\s+written\s+complaint|registered\s+a\s+complaint)\b",
        r"\b(?:insurer|bank|company|customer\s+care)\s+(?:already\s+written\s+to|ko\s+likha|ko\s+complaint|को\s+लिखा|में\s+शिकायत)\b",
        r"(?<!nahi\s)(?<!nahin\s)(?<!नहीं\s)\b(?:likhit\s+)?(?:complaint|shikayat|शिकायत|mail|email|letter)\s+(?:kar\s+di|kar\s+diya|ki\s+thi|kiya\s+tha|ki\b|kiya\b|bheja\s+tha|bheji\s+thi|likha\s+tha|कर\s+दी|की\s+थी|की\b|भेजा\s+था)",
        r"\bmaine\s+.*?\b(?:likha\s+tha|complaint\s+ki|shikayat\s+ki)\b",
    ]

    events: List[Tuple[int, bool]] = []
    for pat in neg_patterns:
        for m in re.finditer(pat, lower):
            events.append((m.end(), False))
    for pat in pos_patterns:
        for m in re.finditer(pat, lower):
            events.append((m.end(), True))

    if events:
        events.sort(key=lambda item: item[0])
        prior = events[-1][1]

    # Detect reply_status
    no_reply_patterns = [
        r"\b(?:no\s+reply|no\s+response|did\s+not\s+reply|haven'?t\s+replied|unanswered)\b",
        r"\b(?:koi\s+)?(?:reply|jawab|response|जवाब|रिप्लाई)\s+(?:nahi|nahin|नहीं)\s+(?:aaya|mila|diya|आया|मिला)\b",
    ]
    unsat_patterns = [
        r"\b(?:claim\s+reject|rejected|repudiated|turned\s+down|refused|unsatisfactory|not\s+satisfied|dissatisfied)\b",
        r"\b(?:bekaar|galat|unsatisfactory)\s+(?:reply|jawab|response)\b",
        r"\b(?:mana\s+kar\s+diya|reject\s+kar\s+diya|thukra\s+diya|रिजेक्ट|ठुकरा\s+दिया|मना\s+कर\s+दिया)\b",
    ]
    sat_patterns = [
        r"\b(?:satisfactory\s+reply|resolved\s+satisfactorily)\b",
    ]

    for pat in no_reply_patterns:
        if re.search(pat, lower):
            reply = "none"
    for pat in unsat_patterns:
        if re.search(pat, lower):
            reply = "unsatisfactory"
    for pat in sat_patterns:
        if re.search(pat, lower):
            reply = "satisfactory"

    return prior, reply


def detect_court_case_pending(text: str) -> Optional[bool]:
    """Detect whether a court or forum case is already pending/decided."""
    lower = normalize_text(text).lower()
    neg = [
        r"\b(?:no\s+court\s+case|not\s+pending\s+in\s+(?:any\s+)?court|no\s+case\s+pending|no\s+other\s+forum)\b",
        r"\b(?:koi\s+(?:court\s+)?case\s+nahi|court\s+mein\s+(?:case\s+)?nahi|kisi\s+court\s+mein\s+nahi)\b",
        r"कोई\s+(?:कोर्ट\s+)?केस\s+नहीं|अदालत\s+में\s+नहीं",
    ]
    pos = [
        r"\b(?:court\s+case\s+(?:is\s+)?pending|pending\s+in\s+(?:a\s+)?court|already\s+in\s+court|filed\s+in\s+court)\b",
        r"\b(?:court\s+mein\s+case\s+chal\s+raha|case\s+chal\s+raha\s+hai|कोर्ट\s+में\s+केस\s+चल\s+रहा)\b",
    ]
    for pat in neg:
        if re.search(pat, lower):
            return False
    for pat in pos:
        if re.search(pat, lower):
            return True
    return None


def detect_reference_no(text: str) -> Optional[str]:
    """Extract reference/ticket/policy/order number if present."""
    norm = normalize_text(text)
    m = re.search(
        r"\b(?:ref(?:erence)?|ticket|policy|claim|order|complaint|utr)\s*(?:no\.?|number|id|#)?\s*[:#-]?\s*([A-Za-z0-9][-A-Za-z0-9/]{3,24})\b",
        norm,
        re.IGNORECASE,
    )
    if m:
        candidate = m.group(1).strip()
        # Avoid matching ordinary words like "rejected" or "number"
        if any(ch.isdigit() for ch in candidate):
            return candidate
    return None


def _detect_correction_marker_between(text: str, span1_raw: str, span2_raw: str) -> Optional[str]:
    """Check if a self-correction marker appears in the text between span1 and span2."""
    lower = normalize_text(text).lower()
    idx1 = lower.find(span1_raw.lower())
    if idx1 == -1:
        return None
    idx2 = lower.find(span2_raw.lower(), idx1 + len(span1_raw))
    if idx2 == -1:
        between = lower[idx1:]
    else:
        between = lower[idx1 + len(span1_raw):idx2 + len(span2_raw)]

    for marker in CORRECTION_MARKERS:
        if marker in between or marker in lower:
            return marker
    return None


def _is_claimed_compensation_context(span: Dict[str, Any]) -> bool:
    """Return True if a number span represents compensation claimed rather than consideration paid."""
    ctx_before = span.get("context_before", "")
    ctx_after = span.get("context_after", "")
    combined = f"{ctx_before} {ctx_after}"
    claim_cues = [
        "compensation", "muawza", "muavza", "मुआवजा", "मुआवज़ा",
        "damages", "harassment", "mental", "claim kar",
        "commission for", "state commission", "national commission",
        "district commission", "ke liye state", "ke liye national",
        "चाहिए", "मांग", "demanding", "seeking",
    ]
    # Note: if "for 60 lakh" follows "State Commission" or precedes "State Commission"
    return any(cue in combined for cue in claim_cues)


def extract_turn(
    state: Optional[ComplaintState],
    transcript: str,
    today_str: Optional[str] = None,
) -> ComplaintState:
    """Run deterministic extraction on `transcript` and update `state` in place (returning a new model)."""
    s = state.model_copy(deep=True) if state is not None else ComplaintState()
    cleaned = normalize_text(transcript)
    if not cleaned:
        return s

    s.transcripts.append(transcript.strip())
    today = resolve_today(today_str)
    awaiting = s.awaiting

    # Track whether any high-stakes field changed during this turn
    changed_slots: List[str] = []

    def _set_slot(slot_name: str, val: Any, conf: str = "high") -> None:
        if val is None:
            return
        old_val = getattr(s, slot_name, None)
        if old_val != val:
            changed_slots.append(slot_name)
        setattr(s, slot_name, val)
        s.confidence[slot_name] = conf

    # 1. Handle confirmation awaiting state ("confirm")
    if awaiting == "confirm":
        yn = extract_yes_no(cleaned)
        num_spans = extract_number_spans(cleaned)
        date_mentions = extract_date_mentions(cleaned, today)
        party, _ = detect_party_name(cleaned)
        has_new_values = bool(num_spans or date_mentions or party)

        if yn is True and not has_new_values:
            s.confirmed = True
            s.awaiting = None
            return s
        # If the user said "nahi, 62 hazaar" or gave a correction during confirm phase:
        s.confirmed = False
        if num_spans:
            target_slot = "claim_amount" if s.domain == "insurance" else "amount_paid"
            old_val = getattr(s, target_slot)
            new_val = num_spans[-1]["value"]
            if old_val is not None and old_val != new_val:
                s.corrections.append(
                    CorrectionRecord(
                        slot=target_slot,
                        previous_value=old_val,
                        corrected_value=new_val,
                        marker="readback-correction",
                        transcript_excerpt=transcript.strip(),
                    )
                )
            _set_slot(target_slot, new_val, num_spans[-1]["confidence"])
            if s.domain == "insurance" and s.amount_paid is None:
                _set_slot("amount_paid", new_val, num_spans[-1]["confidence"])
        if date_mentions:
            target_date_slot = (
                "prior_complaint_date"
                if (s.domain in {"bank", "insurance"} and s.prior_complaint_date is not None and s.event_date is None)
                else "event_date"
            )
            old_d = getattr(s, target_date_slot)
            new_d = date_mentions[-1]["date_str"]
            if old_d is not None and old_d != new_d:
                s.corrections.append(
                    CorrectionRecord(
                        slot=target_date_slot,
                        previous_value=old_d,
                        corrected_value=new_d,
                        marker="readback-correction",
                        transcript_excerpt=transcript.strip(),
                    )
                )
            _set_slot(target_date_slot, new_d, date_mentions[-1]["confidence"])
        if party:
            old_p = s.party_name
            if old_p is not None and old_p != party:
                s.corrections.append(
                    CorrectionRecord(
                        slot="party_name",
                        previous_value=old_p,
                        corrected_value=party,
                        marker="readback-correction",
                        transcript_excerpt=transcript.strip(),
                    )
                )
            _set_slot("party_name", party, "high")
        return s

    # 2. If state.awaiting is set, parse the transcript for THAT slot first
    consumed_awaiting_number = False
    consumed_awaiting_date = False

    if awaiting:
        if awaiting == "domain":
            dom = detect_domain(cleaned)
            if dom:
                _set_slot("domain", dom, "high")
                s.awaiting = None
        elif awaiting in {"prior_complaint", "court_case_pending"}:
            yn = extract_yes_no(cleaned)
            if yn is not None:
                _set_slot(awaiting, yn, "high")
                s.awaiting = None
        elif awaiting == "reply_status":
            _, rep = detect_prior_complaint_and_reply(cleaned)
            if rep:
                _set_slot("reply_status", rep, "high")
                s.awaiting = None
            else:
                yn = extract_yes_no(cleaned)
                if yn is False:
                    _set_slot("reply_status", "none", "high")
                    s.awaiting = None
                elif yn is True:
                    _set_slot("reply_status", "unsatisfactory", "medium")
                    s.awaiting = None
        elif awaiting in {"amount_paid", "amount_claimed", "claim_amount"}:
            spans = extract_number_spans(cleaned)
            if spans:
                if len(spans) >= 2:
                    marker = _detect_correction_marker_between(cleaned, spans[-2]["raw"], spans[-1]["raw"]) or "self-correction"
                    s.corrections.append(
                        CorrectionRecord(
                            slot=awaiting,
                            previous_value=spans[-2]["value"],
                            corrected_value=spans[-1]["value"],
                            marker=marker,
                            transcript_excerpt=transcript.strip(),
                        )
                    )
                _set_slot(awaiting, spans[-1]["value"], spans[-1]["confidence"])
                consumed_awaiting_number = True
                s.awaiting = None
        elif awaiting in {"event_date", "prior_complaint_date"}:
            d_mentions = extract_date_mentions(cleaned, today)
            if d_mentions:
                if len(d_mentions) >= 2:
                    marker = _detect_correction_marker_between(cleaned, d_mentions[-2]["raw"], d_mentions[-1]["raw"]) or "self-correction"
                    s.corrections.append(
                        CorrectionRecord(
                            slot=awaiting,
                            previous_value=d_mentions[-2]["date_str"],
                            corrected_value=d_mentions[-1]["date_str"],
                            marker=marker,
                            transcript_excerpt=transcript.strip(),
                        )
                    )
                _set_slot(awaiting, d_mentions[-1]["date_str"], d_mentions[-1]["confidence"])
                consumed_awaiting_date = True
                s.awaiting = None
        elif awaiting == "party_name":
            party, imp_dom = detect_party_name(cleaned)
            if party:
                _set_slot("party_name", party, "high")
                if s.domain == "unknown" and imp_dom:
                    _set_slot("domain", imp_dom, "medium")
                s.awaiting = None
            elif len(cleaned.split()) <= 5 and extract_yes_no(cleaned) is None:
                _set_slot("party_name", cleaned.strip(), "medium")
                s.awaiting = None

    # 3. General extraction across all slots from the utterance
    party, implied_dom = detect_party_name(cleaned)
    if party:
        _set_slot("party_name", party, "high")

    dom = detect_domain(cleaned) or implied_dom
    if dom and (s.domain == "unknown" or detect_domain(cleaned) is not None):
        _set_slot("domain", dom, "high")

    forum = detect_desired_forum(cleaned)
    if forum:
        _set_slot("desired_forum", forum, "high")

    ref_no = detect_reference_no(cleaned)
    if ref_no:
        _set_slot("reference_no", ref_no, "high")

    prior, reply = detect_prior_complaint_and_reply(cleaned)
    if prior is not None:
        _set_slot("prior_complaint", prior, "high")
    if reply is not None:
        _set_slot("reply_status", reply, "high")
        if reply in {"unsatisfactory", "satisfactory"} and s.prior_complaint is None:
            _set_slot("prior_complaint", True, "medium")

    court = detect_court_case_pending(cleaned)
    if court is not None:
        _set_slot("court_case_pending", court, "high")

    # 4. General number extraction (with self-correction & paid vs claimed separation)
    if not consumed_awaiting_number:
        spans = extract_number_spans(cleaned)
        if spans:
            paid_spans: List[Dict[str, Any]] = []
            claimed_spans: List[Dict[str, Any]] = []

            for sp in spans:
                if s.domain != "insurance" and _is_claimed_compensation_context(sp):
                    claimed_spans.append(sp)
                else:
                    paid_spans.append(sp)

            # If all spans were classified as claimed but amount_paid is still empty and there's only 1 span without explicit compensation word
            if not paid_spans and len(claimed_spans) == 1 and s.amount_paid is None and s.domain == "consumer":
                raw_ctx = f"{claimed_spans[0]['context_before']} {claimed_spans[0]['context_after']}"
                if not any(w in raw_ctx for w in ["compensation", "muawza", "damages", "ke liye", "commission for"]):
                    paid_spans = claimed_spans
                    claimed_spans = []

            target_primary_slot = "claim_amount" if s.domain == "insurance" else "amount_paid"

            if paid_spans:
                if len(paid_spans) >= 2:
                    marker = (
                        _detect_correction_marker_between(cleaned, paid_spans[-2]["raw"], paid_spans[-1]["raw"])
                        or "self-correction"
                    )
                    s.corrections.append(
                        CorrectionRecord(
                            slot=target_primary_slot,
                            previous_value=paid_spans[-2]["value"],
                            corrected_value=paid_spans[-1]["value"],
                            marker=marker,
                            transcript_excerpt=transcript.strip(),
                        )
                    )
                elif getattr(s, target_primary_slot) is not None and getattr(s, target_primary_slot) != paid_spans[-1]["value"]:
                    marker = _detect_correction_marker_between(cleaned, "", paid_spans[-1]["raw"])
                    if marker:
                        s.corrections.append(
                            CorrectionRecord(
                                slot=target_primary_slot,
                                previous_value=getattr(s, target_primary_slot),
                                corrected_value=paid_spans[-1]["value"],
                                marker=marker,
                                transcript_excerpt=transcript.strip(),
                            )
                        )
                _set_slot(target_primary_slot, paid_spans[-1]["value"], paid_spans[-1]["confidence"])
                if s.domain == "insurance" and s.amount_paid is None:
                    _set_slot("amount_paid", paid_spans[-1]["value"], paid_spans[-1]["confidence"])

            if claimed_spans:
                if len(claimed_spans) >= 2:
                    marker = (
                        _detect_correction_marker_between(cleaned, claimed_spans[-2]["raw"], claimed_spans[-1]["raw"])
                        or "self-correction"
                    )
                    s.corrections.append(
                        CorrectionRecord(
                            slot="amount_claimed",
                            previous_value=claimed_spans[-2]["value"],
                            corrected_value=claimed_spans[-1]["value"],
                            marker=marker,
                            transcript_excerpt=transcript.strip(),
                        )
                    )
                _set_slot("amount_claimed", claimed_spans[-1]["value"], claimed_spans[-1]["confidence"])

    # 5. General date extraction (with self-correction and role routing)
    if not consumed_awaiting_date:
        d_mentions = extract_date_mentions(cleaned, today)
        if d_mentions:
            complaint_dates = [d for d in d_mentions if d["role"] == "prior_complaint_date"]
            other_dates = [d for d in d_mentions if d["role"] != "prior_complaint_date"]

            if s.domain in {"bank", "insurance"} and s.prior_complaint is True:
                if complaint_dates and other_dates:
                    _set_slot("event_date", other_dates[-1]["date_str"], other_dates[-1]["confidence"])
                    _set_slot("prior_complaint_date", complaint_dates[-1]["date_str"], complaint_dates[-1]["confidence"])
                else:
                    # Single date or self-corrected date in a bank/insurance complaint with prior_complaint=True
                    if len(d_mentions) >= 2:
                        marker = _detect_correction_marker_between(cleaned, d_mentions[-2]["raw"], d_mentions[-1]["raw"])
                        if marker:
                            s.corrections.append(
                                CorrectionRecord(
                                    slot="prior_complaint_date",
                                    previous_value=d_mentions[-2]["date_str"],
                                    corrected_value=d_mentions[-1]["date_str"],
                                    marker=marker,
                                    transcript_excerpt=transcript.strip(),
                                )
                            )
                    chosen = d_mentions[-1]
                    _set_slot("prior_complaint_date", chosen["date_str"], chosen["confidence"])
                    if s.event_date is None:
                        _set_slot("event_date", chosen["date_str"], chosen["confidence"])
            else:
                if len(d_mentions) >= 2:
                    marker = _detect_correction_marker_between(cleaned, d_mentions[-2]["raw"], d_mentions[-1]["raw"])
                    if marker:
                        s.corrections.append(
                            CorrectionRecord(
                                slot="event_date",
                                previous_value=d_mentions[-2]["date_str"],
                                corrected_value=d_mentions[-1]["date_str"],
                                marker=marker,
                                transcript_excerpt=transcript.strip(),
                            )
                        )
                chosen = d_mentions[-1]
                _set_slot("event_date", chosen["date_str"], chosen["confidence"])
                if chosen["role"] == "prior_complaint_date" and s.prior_complaint is True:
                    _set_slot("prior_complaint_date", chosen["date_str"], chosen["confidence"])

    # Any modification to high-stakes slots invalidates previous readback confirmation
    high_stakes_slots = {"amount_paid", "claim_amount", "event_date", "prior_complaint_date", "party_name"}
    if any(slot in high_stakes_slots for slot in changed_slots):
        s.confirmed = False

    return s


def format_inr(amount: Optional[float]) -> str:
    """Format a number in Indian numbering format (e.g., Rs 65,000 or Rs 50,00,000)."""
    if amount is None:
        return "Not specified"
    n = int(round(amount))
    s = str(abs(n))
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last3
    else:
        formatted = s
    prefix = "-Rs " if n < 0 else "Rs "
    return prefix + formatted


def number_to_speech_words(amount: Optional[float], lang: str = "en-IN") -> str:
    """Group digits for clear speech readback (e.g., 'sixty-five thousand rupees')."""
    if amount is None:
        return ""
    n = int(round(amount))
    if n == 0:
        return "zero rupees"

    ones = [
        "", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
        "seventeen", "eighteen", "nineteen",
    ]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

    def _two_digits(val: int) -> str:
        if val < 20:
            return ones[val]
        t, o = divmod(val, 10)
        return tens[t] + (f"-{ones[o]}" if o else "")

    def _three_digits(val: int) -> str:
        h, rem = divmod(val, 100)
        parts = []
        if h:
            parts.append(f"{ones[h]} hundred")
        if rem:
            parts.append(_two_digits(rem))
        return " ".join(parts)

    parts: List[str] = []
    crores, rem = divmod(n, 10_000_000)
    lakhs, rem = divmod(rem, 100_000)
    thousands, rem = divmod(rem, 1_000)

    if crores:
        parts.append(f"{_three_digits(crores)} crore")
    if lakhs:
        parts.append(f"{_two_digits(lakhs)} lakh")
    if thousands:
        parts.append(f"{_two_digits(thousands)} thousand")
    if rem:
        parts.append(_three_digits(rem))

    words = " ".join(parts).strip()
    return f"{words} rupees"


def build_facts_list(state: ComplaintState) -> List[FactItem]:
    """Build structured FactItem list with confidence chips and self-correction metadata for the UI."""
    correction_lookup: Dict[str, Any] = {}
    for corr in state.corrections:
        correction_lookup[corr.slot] = corr.previous_value

    items: List[FactItem] = []

    def _add(slot: str, label: str, val: Any, fmt: str, high_stakes: bool = False) -> None:
        if val is None or val == "" or (slot == "domain" and val == "unknown"):
            return
        conf = state.confidence.get(slot, "medium")
        items.append(
            FactItem(
                slot=slot,
                label=label,
                value=val,
                formatted_value=fmt,
                confidence=conf,
                high_stakes=high_stakes,
                corrected_from=correction_lookup.get(slot),
            )
        )

    _add("domain", "Domain", state.domain, state.domain.capitalize(), False)
    _add("party_name", "Opposite Party", state.party_name, str(state.party_name), True)
    if state.domain == "insurance" and state.claim_amount is not None:
        _add("claim_amount", "Insurance Claim Amount", state.claim_amount, format_inr(state.claim_amount), True)
    elif state.amount_paid is not None:
        _add("amount_paid", "Consideration / Amount Paid", state.amount_paid, format_inr(state.amount_paid), True)

    if state.amount_claimed is not None:
        _add("amount_claimed", "Compensation Claimed", state.amount_claimed, format_inr(state.amount_claimed), False)

    _add("event_date", "Event / Cause Date", state.event_date, str(state.event_date), True)
    if state.prior_complaint is not None:
        _add(
            "prior_complaint",
            "Written Complaint to Entity",
            state.prior_complaint,
            "Yes" if state.prior_complaint else "No",
            False,
        )
    _add(
        "prior_complaint_date",
        "Prior Complaint / Rejection Date",
        state.prior_complaint_date,
        str(state.prior_complaint_date),
        True,
    )
    if state.reply_status is not None:
        _add("reply_status", "Entity Reply Status", state.reply_status, state.reply_status.capitalize(), False)
    if state.court_case_pending is not None:
        _add(
            "court_case_pending",
            "Court / Forum Case Pending",
            state.court_case_pending,
            "Yes" if state.court_case_pending else "No",
            False,
        )
    _add("desired_forum", "Desired Forum", state.desired_forum, str(state.desired_forum), False)
    _add("reference_no", "Reference / Policy No.", state.reference_no, str(state.reference_no), False)

    return items
