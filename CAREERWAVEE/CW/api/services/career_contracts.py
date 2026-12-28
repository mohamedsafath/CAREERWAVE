"""Canonical career and category normalization contracts for CareerWave.

Single source of truth for:
- Canonical domain categories: STEM, CREATIVE, FINANCE, MEDICAL
- Career-to-category membership (including recovered ML output classes)
- Verified career name aliases
- Strict and fallback category normalization
"""

from __future__ import annotations

from typing import Optional

CANONICAL_CATEGORIES: tuple[str, ...] = ("STEM", "CREATIVE", "FINANCE", "MEDICAL")

_CATEGORY_ALIASES: dict[str, str] = {
    "STEM": "STEM",
    "CREATIVE": "CREATIVE",
    "ARTS": "CREATIVE",
    "FINANCE": "FINANCE",
    "MEDICAL": "MEDICAL",
}

# Maps canonical/ML career names (lowercased) to their canonical display name.
CAREER_ALIASES: dict[str, str] = {
    "ca/cfa": "CA/CFA",
    "ca / cfa": "CA/CFA",
    "cfa": "CA/CFA",
    "chartered accountant": "Chartered Accountant",
    "robotics engineer": "Robotics Engineer",
    "software engineer": "Software Engineer",
    "ux designer": "UX Designer",
    "ui/ux designer": "UX Designer",
    "data scientist": "Data Scientist",
    "ai engineer": "AI Engineer",
    "engineer": "Engineer",
    "it professional": "IT Professional",
    "research assistant": "Research Assistant",
    "it support": "IT Support",
    "technical assistant": "Technical Assistant",
    "biotechnologist": "Biotechnologist",
    "architect": "Architect",
    "doctor": "Doctor",
    "surgeon": "Surgeon",
    "medical researcher": "Medical Researcher",
    "physiotherapist": "Physiotherapist",
    "paramedic": "Paramedic",
    "pharmacist": "Pharmacist",
    "nurse": "Nurse",
    "lab technician": "Lab Technician",
    "creative director": "Creative Director",
    "lead designer": "Lead Designer",
    "artist": "Artist",
    "designer": "Designer",
    "content creator": "Content Creator",
    "animator": "Animator",
    "junior designer": "Junior Designer",
    "illustrator": "Illustrator",
    "crafts assistant": "Crafts Assistant",
    "graphic designer": "Graphic Designer",
    "media": "Media",
    "journalist": "Journalist",
    "filmmaker": "Filmmaker",
    "musician": "Musician",
    "photographer": "Photographer",
    "fashion designer": "Fashion Designer",
    "interior designer": "Interior Designer",
    "actor / performer": "Actor / Performer",
    "investment banker": "Investment Banker",
    "financial analyst": "Financial Analyst",
    "accountant": "Accountant",
    "business analyst": "Business Analyst",
    "auditor": "Auditor",
    "accounts assistant": "Accounts Assistant",
    "clerk": "Clerk",
    "teller": "Teller",
    "business": "Business",
    "entrepreneur": "Entrepreneur",
    "economist": "Economist",
    "insurance professional": "Insurance Professional",
    "tax consultant": "Tax Consultant",
    "banker": "Banker",
}

CATEGORY_WHITELIST: dict[str, set[str]] = {
    "STEM": {
        "Data Scientist", "AI Engineer", "Engineer", "IT Professional", "Research Assistant",
        "IT Support", "Technical Assistant", "Biotechnologist", "Architect", "Doctor", "Pharmacist",
        "Nurse", "Lab Technician", "Software Engineer", "Robotics Engineer",
    },
    "CREATIVE": {
        "Creative Director", "Lead Designer", "Artist", "Designer", "Content Creator", "Animator",
        "Junior Designer", "Illustrator", "Crafts Assistant", "Graphic Designer", "Media", "Journalist",
        "Filmmaker", "Musician", "Photographer", "Fashion Designer", "Interior Designer", "Actor / Performer",
        "UX Designer",
    },
    "FINANCE": {
        "Investment Banker", "Financial Analyst", "Chartered Accountant", "CA/CFA", "Accountant",
        "Business Analyst", "Auditor", "Accounts Assistant", "Clerk", "Teller", "Business",
        "Entrepreneur", "Economist", "Insurance Professional", "Tax Consultant", "Banker",
    },
    "MEDICAL": {
        "Doctor", "Surgeon", "Medical Researcher", "Physiotherapist", "Paramedic", "Nurse",
        "Pharmacist", "Lab Technician", "Biotechnologist",
    },
}

# Primary category for careers that appear in multiple domains (used when inferring category from career).
_PRIMARY_CAREER_CATEGORY: dict[str, str] = {}
for _cat in ("MEDICAL", "STEM", "CREATIVE", "FINANCE"):
    for _c in CATEGORY_WHITELIST[_cat]:
        _PRIMARY_CAREER_CATEGORY.setdefault(_c.lower(), _cat)
# Ensure STEM medical-adjacent roles stay STEM unless explicitly medical
for _stem_core in ("Data Scientist", "AI Engineer", "Engineer", "IT Professional", "Software Engineer", "Robotics Engineer", "Architect"):
    _PRIMARY_CAREER_CATEGORY[_stem_core.lower()] = "STEM"


def try_normalize_category(raw: object) -> Optional[str]:
    """Normalize a category string, returning None if unsupported or empty."""
    if raw is None:
        return None
    cleaned = str(raw).strip().upper()
    if not cleaned:
        return None
    return _CATEGORY_ALIASES.get(cleaned)


def normalize_category(raw: object, *, allow_fallback: bool = False, default: str = "STEM") -> str:
    """Normalize category to one of STEM, CREATIVE, FINANCE, MEDICAL."""
    norm = try_normalize_category(raw)
    if norm is not None:
        return norm
    if allow_fallback:
        return default
    raise ValueError(f"Unsupported category: {raw!r}")


def normalize_career_name(raw: object) -> str:
    """Normalize career string spacing and resolve verified aliases."""
    if raw is None:
        return ""
    cleaned = " ".join(str(raw).strip().split())
    if not cleaned:
        return ""
    return CAREER_ALIASES.get(cleaned.lower(), cleaned)


def infer_category_for_career(career: object) -> Optional[str]:
    """Infer canonical category for a known career name or alias; returns None if unknown."""
    norm_career = normalize_career_name(career)
    if not norm_career:
        return None
    return _PRIMARY_CAREER_CATEGORY.get(norm_career.lower())


def is_career_allowed_for_category(career: object, category: object) -> bool:
    """Return True if career belongs to the canonical category whitelist."""
    cat = try_normalize_category(category)
    if cat is None:
        return False
    norm_career = normalize_career_name(career)
    if not norm_career:
        return False
    return norm_career in CATEGORY_WHITELIST[cat]
