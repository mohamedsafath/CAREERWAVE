"""Canonical versioned feature schema and career taxonomy for CareerWave ML pipelines."""

from __future__ import annotations

from services.career_contracts import CANONICAL_CATEGORIES, CATEGORY_WHITELIST

SCHEMA_VERSION = "careerwave.survey.v1"
TAXONOMY_VERSION = "careerwave.taxonomy.v1"

REQUIRED_NUMERIC_FEATURES: tuple[str, ...] = tuple(f"q{i}" for i in range(1, 11))
OPTIONAL_NUMERIC_FEATURES: tuple[str, ...] = tuple(f"q{i}" for i in range(11, 15))
ALL_NUMERIC_FEATURES: tuple[str, ...] = REQUIRED_NUMERIC_FEATURES + OPTIONAL_NUMERIC_FEATURES
CATEGORICAL_FEATURES: tuple[str, ...] = ("category",)
FEATURE_COLUMNS: tuple[str, ...] = CATEGORICAL_FEATURES + ALL_NUMERIC_FEATURES
TARGET_COLUMN = "recommended_career"

# Demographic, socioeconomic, and PII columns that must never be used as predictors.
PROHIBITED_DEMOGRAPHIC_COLUMNS: frozenset[str] = frozenset({
    "gender", "gender_x", "sex", "region", "school_type", "family_income_level",
    "income", "caste", "religion", "preferred_language", "email", "phone",
    "name", "address", "student_id", "user_id",
})

# Target-derived or post-hoc columns that cause target leakage.
PROHIBITED_LEAKY_COLUMNS: frozenset[str] = frozenset({
    "score", "cwi", "cwi_label", "target", "label_score", "predicted_career",
})

# Representative balanced taxonomy across all 4 canonical categories, grounded in career_contracts.
CANONICAL_TAXONOMY: dict[str, tuple[str, ...]] = {
    "STEM": ("Data Scientist", "AI Engineer", "Software Engineer", "Robotics Engineer", "Engineer"),
    "CREATIVE": ("Designer", "UX Designer", "Graphic Designer", "Animator", "Content Creator"),
    "FINANCE": ("Financial Analyst", "Investment Banker", "Accountant", "CA/CFA", "Business Analyst"),
    "MEDICAL": ("Doctor", "Nurse", "Pharmacist", "Physiotherapist", "Medical Researcher"),
}

for _cat, _careers in CANONICAL_TAXONOMY.items():
    assert _cat in CANONICAL_CATEGORIES
    for _career in _careers:
        assert _career in CATEGORY_WHITELIST[_cat], f"{_career} missing from CATEGORY_WHITELIST[{_cat}]"
