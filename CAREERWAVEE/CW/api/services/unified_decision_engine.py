"""Unified recommendation engine for deterministic cross-module outputs.

Single source of truth:
- rules (survey + mapping)
- ML prediction with confidence
- optional fit signal for alignment score only

LLM is explanation-only and must not override career class.
"""

from __future__ import annotations

from functools import lru_cache
import logging
_logger = logging.getLogger(__name__)

try:
    from database import log_guardrail_event
except ImportError:
    log_guardrail_event = None

from services.ml_recommender import predict_role_with_confidence
from services.recommender import generate_recommendations
from services.survey_engine import calculate_score

_VALID_CATEGORIES = ("STEM", "CREATIVE", "FINANCE", "MEDICAL")

# Category guardrails against ML collapse (e.g., Media dominating all inputs)
_CATEGORY_WHITELIST = {
    "STEM": {
        "Data Scientist", "AI Engineer", "Engineer", "IT Professional", "Research Assistant",
        "IT Support", "Technical Assistant", "Biotechnologist", "Architect", "Doctor", "Pharmacist",
        "Nurse", "Lab Technician",
    },
    "CREATIVE": {
        "Creative Director", "Lead Designer", "Artist", "Designer", "Content Creator", "Animator",
        "Junior Designer", "Illustrator", "Crafts Assistant", "Graphic Designer", "Media", "Journalist",
        "Filmmaker", "Musician", "Photographer", "Fashion Designer", "Interior Designer", "Actor / Performer",
    },
    "FINANCE": {
        "Investment Banker", "Financial Analyst", "Chartered Accountant", "Accountant", "Business Analyst",
        "Auditor", "Accounts Assistant", "Clerk", "Teller", "Business", "Entrepreneur", "Economist",
        "Insurance Professional", "Tax Consultant", "Banker",
    },
    "MEDICAL": {
        "Doctor", "Surgeon", "Medical Researcher", "Physiotherapist", "Paramedic", "Nurse",
        "Pharmacist", "Lab Technician", "Biotechnologist",
    },
}


class DecisionConfig:
    ML_MIN_CONF = 0.62
    ML_STRONG_CONF = 0.80
    SURVEY_STRONG = 0.70
    FIT_LOW_THRESHOLD = 50.0
    CWI_LOW_THRESHOLD = 50.0
    DEGRADED_MAX_CONF = 0.55
    POTENTIAL_STATUS = "Potential-based recommendation"
    STRONG_STATUS = "Strong recommendation"
    EXPLORATION_STATUS = "Exploration Required"
    POTENTIAL_MESSAGE = (
        "You have interest alignment but currently lack required skills. "
        "Improvement plan suggested."
    )
    EXPLORATION_MESSAGE = "No strong career match found. Consider exploring multiple domains."
    STABILITY_NOTE = "Recommendations may slightly vary with small input changes."


def _norm_category(raw: Any) -> str:
    cat = str(raw or "STEM").upper()
    if cat == "ARTS":
        return "CREATIVE"
    if cat not in _VALID_CATEGORIES:
        return "STEM"
    return cat


def _norm_answers(raw: Any) -> list[float]:
    if not isinstance(raw, list):
        return [3.0] * 10
    vals: list[float] = []
    for item in raw[:10]:
        try:
            v = float(item)
        except Exception:
            v = 3.0
        vals.append(max(1.0, min(5.0, v)))
    if len(vals) < 10:
        vals.extend([3.0] * (10 - len(vals)))
    return vals


def _to_5_answers(answers10: list[float]) -> list[int]:
    return [int(round(x)) for x in answers10[:5]]


def _safe_score_01(raw: Any, default: float = 0.55) -> float:
    try:
        v = float(raw)
    except Exception:
        return default
    if v > 1.0:
        v = v / 100.0
    return max(0.0, min(1.0, v))


def _career_allowed_for_category(career: str, category: str) -> bool:
    allowed = _CATEGORY_WHITELIST.get(category, set())
    if not allowed:
        return True
    return career in allowed


def _fit_to_confidence_level(fit_score: float) -> str:
    if fit_score >= 70.0:
        return "High Confidence"
    if fit_score >= 50.0:
        return "Moderate Confidence"
    return "Low Confidence (Potential-Based)"


def _decision_source_label(source: str) -> str:
    src = str(source or "").upper()
    if src in {"ML", "HYBRID"}:
        return "ML"
    return "RULE"


def _dominant_answer_track(avg_answer: float) -> str:
    if avg_answer >= 4.0:
        return "high"
    if avg_answer >= 3.0:
        return "moderate"
    return "low"


def _category_signal_strength(category: str, answers: list[float]) -> float:
    idx = {
        "STEM": [0, 1, 3, 6, 8],
        "CREATIVE": [2, 4, 5, 7, 9],
        "FINANCE": [1, 3, 5, 6, 8],
        "MEDICAL": [0, 2, 4, 7, 9],
    }.get(category, [0, 1, 2, 3, 4])
    vals = [answers[i] for i in idx if i < len(answers)]
    if not vals:
        return 3.0
    return sum(vals) / len(vals)


def _has_conflicting_signals(category: str, answers: list[float], fit_score: float, cwi_score: float) -> bool:
    if not answers:
        return False

    avg_answer = sum(answers) / len(answers)
    spread = max(answers) - min(answers)
    category_strength = _category_signal_strength(category, answers)

    mixed_answers = spread >= 3.0
    category_mismatch = (avg_answer - category_strength) >= 0.9
    fit_cwi_gap = abs(fit_score - cwi_score) >= 25.0

    return mixed_answers or category_mismatch or fit_cwi_gap


def _build_reasoning(
    category: str,
    answers: list[float],
    fit_score: float,
    cwi_score: float,
    base_reason: str,
    recommendation_status: str,
) -> list[str]:
    avg_answer = (sum(answers) / len(answers)) if answers else 3.0
    track = _dominant_answer_track(avg_answer)
    category_label = category.title()

    reasons: list[str] = []

    if track == "high":
        reasons.append(f"Strong interest alignment detected for {category_label}-oriented pathways.")
    elif track == "moderate":
        reasons.append(f"Moderate interest alignment detected for {category_label} pathways.")
    else:
        reasons.append(f"Lower interest consistency detected within {category_label} responses.")

    if fit_score >= 70.0:
        reasons.append("Current profile indicates strong near-term role fit.")
    elif fit_score >= 50.0:
        reasons.append("Current profile indicates partial fit with room for improvement.")
    else:
        reasons.append("Current skill-fit is limited, suggesting a development-first path.")

    if cwi_score >= 70.0:
        reasons.append("Career readiness indicators are strong.")
    elif cwi_score >= 50.0:
        reasons.append("Career readiness indicators are moderate.")
    else:
        reasons.append("Career readiness indicators are currently low.")

    if recommendation_status == DecisionConfig.POTENTIAL_STATUS:
        reasons.append("Recommendation is based on long-term potential rather than immediate readiness.")
    elif recommendation_status == DecisionConfig.EXPLORATION_STATUS:
        reasons.append("Exploration across multiple domains is advised before narrowing to one role.")

    reasons.append(base_reason)
    return reasons


def get_fallback_recommendation(reason: str, category: str | None = None) -> dict[str, Any]:
    cat = _norm_category(category)
    fallback_by_cat = {
        "STEM": "Engineer",
        "CREATIVE": "Designer",
        "FINANCE": "Accountant",
        "MEDICAL": "Doctor",
    }
    return {
        "career": fallback_by_cat.get(cat, "Career Exploration"),
        "confidence": 0.35,
        "source": "FALLBACK",
        "skills_required": ["Communication", "Problem Solving", "Digital Literacy"],
        "reasoning": [reason],
        "fit_score": 45.0,
        "cwi_score": 45.0,
        "confidence_level": _fit_to_confidence_level(45.0),
        "recommendation_status": DecisionConfig.POTENTIAL_STATUS,
        "message": DecisionConfig.POTENTIAL_MESSAGE,
        "decision_source": "RULE",
        "alternatives": [],
        "stability_note": DecisionConfig.STABILITY_NOTE,
    }


def _to_standard_output(
    career: str,
    confidence: float,
    source: str,
    skills_required: list[str],
    reasoning: str,
    fit_score: float,
) -> dict[str, Any]:
    return {
        "career": career,
        "confidence": round(max(0.0, min(1.0, confidence)), 3),
        "source": source,
        "skills_required": skills_required,
        "reasoning": reasoning,
        "fit_score": round(max(0.0, min(100.0, float(fit_score))), 2),
    }


@lru_cache(maxsize=1024)
def _compute_bundle_cached(
    category: str,
    answers_key: tuple[float, ...],
    locked_career: str,
    fit_score_raw: float | None,
    cwi_score_raw: float | None,
) -> dict[str, Any]:
    answers = list(answers_key)

    score_data = calculate_score(category, answers)
    rule_rec = generate_recommendations(category, score_data)

    rule_careers = rule_rec.get("careers") if isinstance(rule_rec, dict) else []
    if not isinstance(rule_careers, list):
        rule_careers = []
    rule_top = (rule_careers[0] if rule_careers else "Career Exploration").strip()

    ml_top, ml_conf = predict_role_with_confidence(answers[:5], category=category, score=score_data.get("score"))
    if not isinstance(ml_top, str):
        ml_top = "Unknown"

    survey_strength = max(0.0, min(1.0, (float(score_data.get("score", 3.0)) - 1.0) / 4.0))

    # Guard: do not allow ML to dominate with off-category predictions.
    if ml_top != "Unknown" and not _career_allowed_for_category(ml_top, category):
        _logger.warning("[GUARDRAIL TRIGGER] Category mismatch: raw_prediction='%s' is not allowed for category='%s'. Confidence capped to 0.39.", ml_top, category)
        if log_guardrail_event is not None:
            try:
                log_guardrail_event(None, category, ml_top, rule_top or "Category Whitelist", "Category whitelist guardrail capped confidence due to domain mismatch")
            except Exception as ge:
                _logger.error("[GUARDRAIL EVENT LOG FAILED] %s", ge)
        ml_conf = min(ml_conf, 0.39)

    if locked_career:
        final_career = locked_career
        source = "CONTEXT"
        confidence = max(0.7, survey_strength)
        reasoning = "Using previously selected target career from user context for consistency."
    elif ml_top != "Unknown" and rule_top and ml_top.lower() == rule_top.lower():
        final_career = ml_top
        source = "HYBRID"
        confidence = max(0.82, survey_strength, ml_conf)
        reasoning = "ML and rule-based engines agree on the same career."
    elif ml_top != "Unknown" and rule_top and ml_top.lower() != rule_top.lower():
        # Conflict policy with explicit thresholds.
        if ml_conf >= DecisionConfig.ML_STRONG_CONF and survey_strength >= DecisionConfig.SURVEY_STRONG:
            final_career = ml_top
            source = "HYBRID"
            confidence = max(0.75, ml_conf, survey_strength)
            reasoning = "Conflict detected; ML selected due to high model confidence and strong survey signal."
        elif ml_conf >= DecisionConfig.ML_MIN_CONF and survey_strength < DecisionConfig.SURVEY_STRONG:
            final_career = ml_top
            source = "HYBRID"
            confidence = max(0.66, ml_conf)
            reasoning = "Conflict detected; ML selected because survey signal is not strong enough."
        else:
            final_career = rule_top
            source = "RULE"
            confidence = max(0.68, survey_strength)
            reasoning = "Conflict detected; rule engine selected because ML confidence was below threshold."
    elif ml_top != "Unknown" and ml_conf >= DecisionConfig.ML_MIN_CONF:
        final_career = ml_top
        source = "ML"
        confidence = max(0.65, ml_conf, survey_strength)
        reasoning = "Using ML prediction because confidence is above threshold."
    else:
        final_career = rule_top
        source = "RULE"
        confidence = max(0.62, survey_strength)
        reasoning = "Using deterministic rule-based recommendation."

    career_skills = rule_rec.get("career_skills", {}) if isinstance(rule_rec, dict) else {}
    skills_required: list[str] = []
    if isinstance(career_skills, dict):
        skills_required = career_skills.get(final_career, []) or []
    if not skills_required and isinstance(rule_rec, dict):
        raw_skills = rule_rec.get("skills", [])
        if isinstance(raw_skills, list):
            skills_required = raw_skills[:8]

    if fit_score_raw is None:
        fit_score = survey_strength * 100.0
    else:
        fit_score = _safe_score_01(fit_score_raw, default=survey_strength) * 100.0

    if cwi_score_raw is None:
        cwi_score = survey_strength * 100.0
    else:
        cwi_score = _safe_score_01(cwi_score_raw, default=survey_strength) * 100.0

    alternative_careers: list[str] = []
    if isinstance(rule_careers, list):
        alternative_careers = [c for c in rule_careers if isinstance(c, str) and c.strip() and c != final_career][:3]

    # Safety downgrade: if both fit and CWI are low, reduce recommendation confidence
    # and present alternatives to avoid overconfident low-quality guidance.
    if fit_score < DecisionConfig.FIT_LOW_THRESHOLD and cwi_score < DecisionConfig.CWI_LOW_THRESHOLD:
        confidence = min(confidence, DecisionConfig.DEGRADED_MAX_CONF)
        source = "DEGRADED"
        reasoning = (
            f"{reasoning} Confidence downgraded because both fit ({fit_score:.1f}) and CWI ({cwi_score:.1f}) "
            "are below safety thresholds."
        )

        if not alternative_careers:
            alt_pool = [c for c in _CATEGORY_WHITELIST.get(category, set()) if c != final_career]
            alternative_careers = sorted(alt_pool)[:3]

    recommendation = _to_standard_output(
        career=final_career,
        confidence=confidence,
        source=source,
        skills_required=skills_required,
        reasoning=reasoning,
        fit_score=fit_score,
    )
    fit_score_rounded = recommendation["fit_score"]
    cwi_score_rounded = round(max(0.0, min(100.0, float(cwi_score))), 2)
    recommendation["cwi_score"] = cwi_score_rounded

    recommendation_status = DecisionConfig.STRONG_STATUS
    message = ""

    if fit_score_rounded < DecisionConfig.FIT_LOW_THRESHOLD:
        recommendation_status = DecisionConfig.POTENTIAL_STATUS
        message = DecisionConfig.POTENTIAL_MESSAGE

    if fit_score_rounded < 40.0 and cwi_score_rounded < 40.0:
        recommendation_status = DecisionConfig.EXPLORATION_STATUS
        message = DecisionConfig.EXPLORATION_MESSAGE

    conflicting_signals = _has_conflicting_signals(category, answers, fit_score_rounded, cwi_score_rounded)
    if conflicting_signals and len(alternative_careers) < 2:
        alt_pool = [c for c in _CATEGORY_WHITELIST.get(category, set()) if c != final_career]
        for c in sorted(alt_pool):
            if c not in alternative_careers:
                alternative_careers.append(c)
            if len(alternative_careers) >= 3:
                break

    recommendation["confidence_level"] = _fit_to_confidence_level(fit_score_rounded)
    recommendation["recommendation_status"] = recommendation_status
    recommendation["decision_source"] = _decision_source_label(source)
    recommendation["reasoning"] = _build_reasoning(
        category=category,
        answers=answers,
        fit_score=fit_score_rounded,
        cwi_score=cwi_score_rounded,
        base_reason=reasoning,
        recommendation_status=recommendation_status,
    )
    recommendation["message"] = message
    recommendation["alternatives"] = alternative_careers[:3] if conflicting_signals else []
    recommendation["stability_note"] = DecisionConfig.STABILITY_NOTE

    if alternative_careers:
        recommendation["alternative_careers"] = alternative_careers[:3]

    return {
        "recommendation": recommendation,
        "score_data": score_data,
        "rule_recommendations": rule_rec,
        "ml": {"career": ml_top, "confidence": round(float(ml_conf), 3)},
    }


def get_recommendation_bundle(user_data: dict[str, Any] | None) -> dict[str, Any]:
    data = user_data or {}
    category = _norm_category(data.get("category"))
    answers = _norm_answers(data.get("answers"))
    locked_career = str(data.get("top_career") or data.get("career") or "").strip()

    fit_raw = data.get("fit_score")
    fit_raw_float = None
    if fit_raw is not None:
        try:
            fit_raw_float = float(fit_raw)
        except Exception:
            fit_raw_float = None

    cwi_raw = data.get("cwi_score", data.get("cwi"))
    cwi_raw_float = None
    if cwi_raw is not None:
        try:
            cwi_raw_float = float(cwi_raw)
        except Exception:
            cwi_raw_float = None

    return _compute_bundle_cached(category, tuple(answers), locked_career, fit_raw_float, cwi_raw_float)


def get_final_recommendation(user_data: dict[str, Any] | None) -> dict[str, Any]:
    try:
        return get_recommendation_bundle(user_data).get("recommendation")
    except Exception:
        category = None
        if isinstance(user_data, dict):
            category = user_data.get("category")
        return get_fallback_recommendation(
            "Fallback triggered because recommendation pipeline failed.",
            category=category,
        )
