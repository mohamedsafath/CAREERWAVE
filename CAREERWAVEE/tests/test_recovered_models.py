"""Check the recovered inference contract without needing binaries in CI."""
import math
from pathlib import Path
import sys
from unittest.mock import Mock

import numpy as np
import pytest

API = Path(__file__).resolve().parents[1] / "CW" / "api"
sys.path.insert(0, str(API))
from services import ml_recommender as ml


def test_survey_prediction_uses_encoded_category_and_exact_features(monkeypatch):
    classifier = Mock()
    classifier.predict.return_value = np.array([1])
    classifier.predict_proba.return_value = np.array([[0.2, 0.8]])
    category = Mock()
    category.transform.return_value = np.array([2])
    label = Mock()
    label.inverse_transform.return_value = np.array(["Engineer"])
    monkeypatch.setattr(ml, "_survey", {"model": classifier, "category_encoder": category, "label_encoder": label})
    assert ml.predict_role_with_confidence([5, 4, 3, 2, 1], "STEM", 3.8) == ("Engineer", 0.8)
    category.transform.assert_called_once_with(["STEM"])
    frame = classifier.predict.call_args.args[0]
    assert list(frame.columns) == ml._FEATURES
    assert frame.iloc[0].tolist() == [2, 5, 4, 3, 2, 1, 3.8]


@pytest.mark.parametrize("answers,category,score", [
    ([1] * 5, "MEDICAL", 3), ([1] * 5, None, 3), ([1] * 4, "STEM", 3),
    ([1] * 5, "FINANCE", None), ([1, 2, 3, 4, float("nan")], "STEM", 3),
    ([1] * 5, "STEM", 8),
])
def test_unsupported_inputs_do_not_invoke_model(monkeypatch, answers, category, score):
    classifier = Mock()
    monkeypatch.setattr(ml, "_survey", {"model": classifier})
    assert ml.predict_role_with_confidence(answers, category, score) == ("Unknown", 0)
    classifier.predict.assert_not_called()


def test_missing_model_falls_back(monkeypatch):
    monkeypatch.setattr(ml, "_survey", None)
    assert not ml.survey_model_available()
    assert ml.predict_role([3] * 5, "STEM", 3) == "Unknown"


@pytest.mark.skipif(not ml.survey_model_available(), reason="Private model not installed")
def test_recovered_survey_model_supports_three_categories():
    for category in ("STEM", "CREATIVE", "FINANCE"):
        role, confidence = ml.predict_role_with_confidence([5, 4, 4, 5, 3], category, 4.2)
        assert role != "Unknown"
        assert math.isfinite(confidence) and 0 <= confidence <= 1


def test_recovered_cwi_endpoint():
    import app as module
    if module.cwi_model is None:
        pytest.skip("Private CWI model not installed")
    with module.app.test_client() as client:
        result = client.post("/api/predict-cwi", json={
            "category": "STEM", "q1": 5, "q2": 4, "q3": 4, "q4": 5, "q5": 3,
            "interest_match": 80, "skill_match": 75, "academic_score": 85,
            "personality_alignment": 80, "demand_score": 75,
        })
        assert result.status_code == 200
        assert math.isfinite(result.json["cwi"])
        health = client.get("/healthz").json["features"]
        assert health["cwi_model_loaded"] is True
        assert health["survey_model_loaded"] == ml.survey_model_available()
