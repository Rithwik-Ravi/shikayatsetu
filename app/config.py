"""Configuration and runtime rules loader for ShikayatSetu."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

import yaml

APP_VERSION = "1.0.0"
BASE_DIR = Path(__file__).resolve().parent.parent
RULES_PATH = BASE_DIR / "rules" / "rules.yaml"
WEB_DIR = BASE_DIR / "web"

# Statutory thresholds
CPA_DISTRICT_MAX = 5_000_000          # Rs 50,00,000 (50 lakh)
CPA_STATE_MAX = 20_000_000            # Rs 2,00,00,000 (2 crore)
CPA_LIMITATION_YEARS = 2              # 2 years from cause of action

OMBUDSMAN_WAIT_DAYS = 30              # 30 days wait after Step-1 written complaint
RBI_LIMITATION_DAYS = 90              # RB-IOS, 2026 (Q16 & Q17): 90 days from reply or from 30-day timeline expiry (120 days if no reply)
OMBUDSMAN_LIMITATION_YEARS = 1        # Insurance Ombudsman Rules, 2017 (Rule 14): 1 year from reply (or 1 year + 30 days if no reply)

# Verified on https://www.cioins.co.in/Faqs (Q9 & Q11): Rs 50 lakh ceiling
# (Originally Rs 30 lakh under unamended Rule 17(3) of Insurance Ombudsman Rules, 2017)
DEFAULT_INSURANCE_CEILING = 5_000_000

PLACEHOLDER_KEYS = {
    "",
    "your_sarvam_api_key_here",
    "your_openai_api_key_here",
    "none",
    "null",
}


def get_insurance_ceiling() -> int:
    """Return configured Insurance Ombudsman claim ceiling in INR."""
    raw = os.getenv("INSURANCE_OMBUDSMAN_CEILING", "").strip()
    if raw:
        try:
            val = int(float(raw))
            if val > 0:
                return val
        except ValueError:
            pass
    return DEFAULT_INSURANCE_CEILING


def get_api_keys() -> Dict[str, str]:
    """Return active non-placeholder optional cloud keys."""
    keys: Dict[str, str] = {}
    for key_name in ("SARVAM_API_KEY", "OPENAI_API_KEY"):
        val = os.getenv(key_name, "").strip()
        if val and val.lower() not in PLACEHOLDER_KEYS:
            keys[key_name] = val
    return keys


def get_status_info() -> Dict[str, Any]:
    """Return application mode, missing optional keys, and version."""
    expected = ["SARVAM_API_KEY", "OPENAI_API_KEY"]
    active = get_api_keys()
    missing = [k for k in expected if k not in active]
    mode = "cloud" if active else "local"
    return {
        "mode": mode,
        "missing_keys": missing,
        "version": APP_VERSION,
        "insurance_ombudsman_ceiling": get_insurance_ceiling(),
        "message": (
            "Cloud keys not set: running deterministic local mode (no keys required)."
            if mode == "local"
            else f"Cloud extractor available ({', '.join(active.keys())}); deterministic engine active."
        ),
    }


def load_rules(path: Path = RULES_PATH) -> Dict[str, Dict[str, Any]]:
    """Load rules/rules.yaml at startup and index by rule id."""
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    rules_list: List[Dict[str, Any]] = data.get("rules", [])
    indexed: Dict[str, Dict[str, Any]] = {}
    for item in rules_list:
        rule_id = item.get("id")
        if rule_id:
            indexed[rule_id] = item
    return indexed


RULES_BY_ID: Dict[str, Dict[str, Any]] = load_rules()
