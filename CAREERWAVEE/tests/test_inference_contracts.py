"""Unit and integration tests for inference contracts, guardrails, CWI, and model loading."""

from pathlib import Path
import sys
from unittest.mock import patch

import pytest

API_DIR = Path(__file__).resolve().parents[1] / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from services import career_contracts as cc
from services import groq_recommender, ml_recommender, recommender
from services.career_fit_score import CareerFitScorer
from services.unified_decision_engine import _compute_bundle_cached, get_final_recommendation


def test_category_normalization_and_whitespace():
    assert cc.normalize_category("  stem ") == "STEM"
    assert cc.normalize_category("arts") == "CREATIVE"
    assert cc.normalize_category("Creative") == "CREATIVE"
    assert cc.normalize_category(" finance ") == "FINANCE"
    assert cc.normalize_category("medical") == "MEDICAL"
    assert cc.try_normalize_category("unknown") is None
    with pytest.raises(ValueError):
        cc.normalize_category("astrology")


@pytest.mark.parametrize("career,category", [
    ("CA/CFA", "FINANCE"),
    ("Robotics Engineer", "STEM"),
    ("Software Engineer", "STEM"),
    ("UX Designer", "CREATIVE"),
])
def test_previously_missing_ml_classes_in_whitelist_and_resources(career, category):
    assert cc.is_career_allowed_for_category(career, category) is True
    assert cc.infer_category_for_career(career) == category
    rec = recommender.generate_recommendations(category, {"score": 4.5, "answers": [5] * 10})
    assert isinstance(rec["careers"], list) and len(rec["careers"]) > 0


def test_career_aliases_and_category_mismatch():
    assert cc.normalize_career_name("  ca / cfa ") == "CA/CFA"
    assert cc.normalize_career_name("ui/ux designer") == "UX Designer"
    assert cc.is_career_allowed_for_category("CA/CFA", "STEM") is False
    assert cc.is_career_allowed_for_category("Robotics Engineer", "FINANCE") is False


def test_experimental_ml_disabled_by_default(monkeypatch):
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    assert ml_recommender.experimental_ml_enabled() is False
    _compute_bundle_cached.cache_clear()
    with patch("services.unified_decision_engine.predict_role_with_confidence") as mock_ml:
        rec = get_final_recommendation({"category": "STEM", "answers": [4] * 10})
        mock_ml.assert_not_called()
    assert rec["decision_source"] == "RULE"
    assert rec["ml_experimental"] is False


def test_experimental_ml_cannot_override_rule_on_conflict(monkeypatch):
    monkeypatch.setenv("CAREERWAVE_EXPERIMENTAL_ML", "true")
    assert ml_recommender.experimental_ml_enabled() is True
    _compute_bundle_cached.cache_clear()
    with patch(
        "services.unified_decision_engine.predict_experimental_with_explanation",
        return_value={"enabled": True, "available": True, "predicted_career": "Robotics Engineer", "experimental_probability": 0.99},
    ):
        rec = get_final_recommendation({"category": "STEM", "answers": [4] * 10})
    assert rec["decision_source"] == "RULE"
    assert rec["ml_experimental"] is True


def test_medical_recommendations_work_offline(monkeypatch):
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    _compute_bundle_cached.cache_clear()
    rec = get_final_recommendation({"category": "MEDICAL", "answers": [5] * 10})
    assert cc.is_career_allowed_for_category(rec["career"], "MEDICAL") is True
    assert rec["decision_source"] == "RULE"


def test_dead_grade_model_not_loaded_at_import():
    assert not hasattr(recommender, "grade_model")
    assert not hasattr(recommender, "grade_le")
    scorer = CareerFitScorer(use_random_forest=False)
    assert scorer.rf_model is None


def test_groq_insights_offline_fallback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    res = groq_recommender.generate_career_insights("Data Scientist")
    assert res["career"] == "Data Scientist"
    assert res["source"] == "OFFLINE_FALLBACK"


def test_cwi_contract_validation_and_deterministic_scoring(monkeypatch):
    import app as module
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    monkeypatch.setattr(module, "cwi_model", object())
    module.app.config.update(TESTING=True)

    with module.app.test_client() as client:
        ok = client.post("/api/cwi", json={
            "career": "Data Scientist",
            "category": "STEM",
            "interest": 80,
            "skill": 70,
            "academics": 90,
            "personality": 75,
            "demand": 85,
            "survey_answers": [4, 4, 5, 4, 4],
        })
        assert ok.status_code == 200
        assert ok.json["career"] == "Data Scientist"
        assert ok.json["category"] == "STEM"
        assert ok.json["scoring_method"] == "deterministic"
        assert 0 <= ok.json["cwi"] <= 100

        med = client.post("/api/cwi", json={
            "career": "Doctor",
            "category": "MEDICAL",
            "interest": 85,
            "skill": 80,
            "academics": 90,
            "personality": 80,
            "demand": 85,
        })
        assert med.status_code == 200
        assert med.json["category"] == "MEDICAL"
        assert med.json["scoring_method"] == "deterministic"

        for bad_payload in [
            {"career": "Doctor", "category": "INVALID", "interest": 50, "skill": 50, "academics": 50, "personality": 50, "demand": 50},
            {"career": "Doctor", "category": "STEM", "interest": 150, "skill": 50, "academics": 50, "personality": 50, "demand": 50},
            {"career": "Doctor", "category": "STEM", "interest": "abc", "skill": 50, "academics": 50, "personality": 50, "demand": 50},
            {"career": "Doctor", "category": "STEM", "interest": 50},
        ]:
            res = client.post("/api/cwi", json=bad_payload)
            assert res.status_code == 400

        nan_res = client.post("/api/cwi", data='{"career":"Doctor","category":"STEM","interest":NaN,"skill":50,"academics":50,"personality":50,"demand":50}', content_type="application/json")
        assert nan_res.status_code == 400


def test_cwi_html_contains_career_and_category_inputs():
    html = (API_DIR / "frontend" / "cwi.html").read_text(encoding="utf-8")
    assert 'name="career"' in html
    assert 'name="category"' in html


def test_recommend_endpoints_across_all_categories(monkeypatch):
    import app as module
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    module.app.config.update(TESTING=True)

    with module.app.test_client() as client, patch("app.get_user_by_token", return_value={"id": 1, "email": "test@example.com"}):
        headers = {"Authorization": "Bearer test-token"}
        for cat in ("STEM", "CREATIVE", "FINANCE", "MEDICAL"):
            s_res = client.get(f"/survey/{cat}")
            assert s_res.status_code == 200
            r_res = client.post("/recommend", json={"category": cat, "answers": [4] * 10}, headers=headers)
            assert r_res.status_code == 200
            assert r_res.json["recommendation"]["decision_source"] == "RULE"

        bad = client.post("/recommend", json={"category": "ASTROLOGY", "answers": [4] * 10}, headers=headers)
        assert bad.status_code == 400
        assert "recommendation" in bad.json
