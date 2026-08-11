from unittest.mock import patch

import pytest

from services import unified_decision_engine as ude
from services.recommender import generate_recommendations
from services.survey_engine import calculate_score


@pytest.mark.parametrize(
    "category,answers,expected_bucket",
    [
        ("STEM", [1] * 10, "low"),
        ("STEM", [3] * 10, "mid"),
        ("STEM", [5] * 10, "high"),
        ("CREATIVE", [1] * 10, "low"),
        ("CREATIVE", [3] * 10, "mid"),
        ("CREATIVE", [5] * 10, "high"),
        ("FINANCE", [1] * 10, "low"),
        ("FINANCE", [3] * 10, "mid"),
        ("FINANCE", [5] * 10, "high"),
        ("MEDICAL", [1] * 10, "low"),
        ("MEDICAL", [3] * 10, "mid"),
        ("MEDICAL", [5] * 10, "high"),
    ],
)
def test_rule_outputs_defined(category, answers, expected_bucket):
    score_data = calculate_score(category, answers)
    out = generate_recommendations(category, score_data)

    for key in ("careers", "skills", "career_exams", "career_colleges", "career_skills", "career_internships"):
        assert key in out
        assert out[key] is not None

    assert isinstance(out["careers"], list)
    assert len(out["careers"]) > 0


def test_rule_engine_coverage_40_cases():
    # 40+ generated cases for normal/boundary/invalid/conflicting scenarios
    categories = ["STEM", "CREATIVE", "FINANCE", "MEDICAL", "ARTS", "INVALID"]
    score_shapes = [
        {"score": 0, "answers": [1] * 10},
        {"score": 2.49, "answers": [2] * 10},
        {"score": 2.5, "answers": [3] * 10},
        {"score": 4.49, "answers": [4] * 10},
        {"score": 4.5, "answers": [5] * 10},
        {"score": 5, "answers": [5] * 10},
        {"score": None, "answers": None},
    ]

    cases = []
    for c in categories:
        for s in score_shapes:
            cases.append((c, s))

    assert len(cases) >= 42

    failures = []
    for category, score_data in cases:
        actual = generate_recommendations(category, score_data)
        expected = "defined_nonempty_output"
        ok = isinstance(actual, dict) and isinstance(actual.get("careers"), list) and len(actual["careers"]) > 0
        if not ok:
            failures.append(
                {
                    "input": {"category": category, "score_data": score_data},
                    "expected": expected,
                    "actual": actual,
                    "pass": ok,
                }
            )

    # Input/Expected/Actual/PassFail style diagnostics
    assert not failures, f"Rule validation failures: {failures[:3]}"


def test_unified_conflict_ml_vs_rule_low_confidence():
    with patch.object(ude, "predict_role_with_confidence", return_value=("Media", 0.50)), patch.object(
        ude, "generate_recommendations", return_value={"careers": ["Engineer"], "career_skills": {"Engineer": ["Math"]}}
    ):
        rec = ude.get_final_recommendation({"category": "STEM", "answers": [3] * 10})
    assert rec["career"] == "Engineer"
    assert rec["source"] in ("RULE", "HYBRID")


@pytest.mark.parametrize("conf", [0.49, 0.50, 0.51])
def test_unified_threshold_stability(conf):
    with patch.object(ude, "predict_role_with_confidence", return_value=("Engineer", conf)), patch.object(
        ude, "generate_recommendations", return_value={"careers": ["Data Scientist"], "career_skills": {"Data Scientist": ["Python"]}}
    ):
        rec1 = ude.get_final_recommendation({"category": "STEM", "answers": [3] * 10})
        rec2 = ude.get_final_recommendation({"category": "STEM", "answers": [3] * 10})

    assert rec1["career"] == rec2["career"]
    assert rec1["source"] == rec2["source"]


def test_unified_category_guardrail_mismatch():
    with patch.object(ude, "predict_role_with_confidence", return_value=("Media", 0.95)), patch.object(
        ude, "generate_recommendations", return_value={"careers": ["Engineer"], "career_skills": {"Engineer": ["Math"]}}
    ):
        rec = ude.get_final_recommendation({"category": "STEM", "answers": [4] * 10})

    # Guardrail should prevent off-category domination
    assert rec["career"] != "Media"
