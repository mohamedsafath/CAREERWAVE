"""
Unit tests for Unified Decision Engine & Category Whitelist Guardrails (services/unified_decision_engine.py)
"""

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import pytest
from services.unified_decision_engine import (
    get_final_recommendation,
    get_fallback_recommendation,
    _career_allowed_for_category,
    _norm_category,
)


def test_category_whitelist_logic():
    """Verify that _career_allowed_for_category accurately enforces category boundaries."""
    assert _career_allowed_for_category("Data Scientist", _norm_category("STEM")) is True
    assert _career_allowed_for_category("Data Scientist", _norm_category("CREATIVE")) is False
    assert _career_allowed_for_category("Doctor", _norm_category("MEDICAL")) is True
    assert _career_allowed_for_category("Doctor", _norm_category("FINANCE")) is False


def test_guardrail_override_out_of_bounds():
    """Verify get_final_recommendation overrides an out-of-bounds ML prediction with category whitelist rule."""
    payload = {
        "category": "MEDICAL",
        "answers": [5, 5, 5, 5, 5],
        "marks10": 90,
        "marks12": 92,
        "skills": "Biology, Patient Care"
    }
    rec = get_final_recommendation(payload)
    assert rec is not None
    assert "career" in rec
    # Returned career must belong to MEDICAL category whitelist
    assert _career_allowed_for_category(rec["career"], _norm_category("MEDICAL")) is True


def test_fallback_recommendation_structure():
    """Verify get_fallback_recommendation returns valid structure on errors."""
    fallback = get_fallback_recommendation("Test failure reason")
    assert fallback is not None
    assert "career" in fallback
    assert fallback["source"] in ("FALLBACK", "rule_fallback")
