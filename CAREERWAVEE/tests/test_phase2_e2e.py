"""End-to-end Phase 2 verification tests for all operating modes, boundaries, CWI, and E2E flows."""

import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import joblib
import numpy as np
import pytest

API_DIR = Path(__file__).resolve().parents[1] / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.data_preparation import generate_synthetic_survey_dataset
from ml.explainability import compute_uncertainty_status, explain_logistic_regression_prediction
from ml.feature_adapter import adapt_survey_payload
from ml.feature_schema import SCHEMA_VERSION
from ml.training import train_candidate_model
from services import ml_recommender as ml
from services.unified_decision_engine import _compute_bundle_cached, get_final_recommendation


def test_ten_experimental_operating_modes(monkeypatch, tmp_path):
    df = generate_synthetic_survey_dataset(n_samples=80, seed=42)
    bundle = train_candidate_model(df, algorithm="logistic_regression", seed=42)
    valid_pkl = tmp_path / "valid.pkl"
    joblib.dump(bundle, valid_pkl)
    valid_sha = hashlib.sha256(valid_pkl.read_bytes()).hexdigest()

    corrupt_pkl = tmp_path / "corrupt.pkl"
    corrupt_pkl.write_bytes(b"not-a-valid-pickle")
    corrupt_sha = hashlib.sha256(corrupt_pkl.read_bytes()).hexdigest()

    reg_path = tmp_path / "reg.json"

    def _set_reg(path_str="valid.pkl", sha=valid_sha, status="evaluated_synthetic", schema=SCHEMA_VERSION):
        reg_path.write_text(json.dumps({
            "survey_classifier_logistic_regression": {
                "versions": {
                    "survey-v1": {
                        "path": path_str,
                        "sha256": sha,
                        "status": status,
                        "feature_schema_version": schema,
                        "dataset_provenance": "SYNTHETIC_RULE_APPROXIMATION",
                    }
                }
            }
        }), encoding="utf-8")

    # 1. Disabled
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    _compute_bundle_cached.cache_clear()
    r1 = get_final_recommendation({"category": "STEM", "answers": [4] * 10})
    assert r1["decision_source"] == "RULE" and r1["experimental_ml"]["status"] == "disabled"

    # 2. Valid artifact
    monkeypatch.setenv("CAREERWAVE_EXPERIMENTAL_ML", "true")
    ml._experimental_cache.clear()
    _set_reg()
    loaded, st = ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path)
    assert st == "ok" and loaded is not None

    # 3. Missing artifact
    ml._experimental_cache.clear()
    _set_reg(path_str="missing.pkl")
    assert ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path) == (None, "artifact_missing")

    # 4. Corrupt artifact
    ml._experimental_cache.clear()
    _set_reg(path_str="corrupt.pkl", sha=corrupt_sha)
    assert ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path) == (None, "load_error")

    # 5. Bad checksum
    ml._experimental_cache.clear()
    _set_reg(sha="f" * 64)
    assert ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path) == (None, "checksum_mismatch")

    # 6. Incompatible schema
    ml._experimental_cache.clear()
    _set_reg(schema="old.schema.v0")
    assert ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path) == (None, "incompatible_feature_schema")

    # 7. Incompatible taxonomy / category mismatch abstention
    bundle_meta = {**bundle, "model_version": "survey-v1", "dataset_provenance": "SYNTHETIC_RULE_APPROXIMATION"}
    with patch.object(ml, "load_experimental_logistic_regression", return_value=(bundle_meta, "ok")):
        with patch.object(bundle_meta["pipeline"], "predict_proba", return_value=np.array([[0.99] + [0.0005] * (len(bundle_meta["label_encoder"].classes_) - 1)])):
            # class 0 is Accountant (FINANCE), tested under MEDICAL
            out = ml.predict_experimental_with_explanation([4] * 10, category="MEDICAL")
            assert out["abstained"] is True
            assert out["uncertainty_status"] == "abstained_category_mismatch"

    # 8. Unsupported registry status
    ml._experimental_cache.clear()
    _set_reg(status="retired")
    assert ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path) == (None, "unsupported_status:retired")

    # 9. Invalid survey input
    with patch.object(ml, "load_experimental_logistic_regression", return_value=(bundle_meta, "ok")):
        bad_out = ml.predict_experimental_with_explanation([9] * 10, category="STEM")
        assert bad_out["available"] is False and bad_out["status"].startswith("invalid_input:")

    # 10. Disagreement with rule engine preserves rule output
    _compute_bundle_cached.cache_clear()
    with patch("services.unified_decision_engine.predict_experimental_with_explanation", return_value={"enabled": True, "available": True, "predicted_career": "Robotics Engineer", "experimental_probability": 0.95}):
        dis = get_final_recommendation({"category": "STEM", "answers": [4] * 10})
        assert dis["decision_source"] == "RULE" and dis["disagreement"] is True


def test_confidence_boundaries_and_imputed_feature_exclusion():
    classes = ["A", "B", "C"]
    below = compute_uncertainty_status(np.array([0.249, 0.249, 0.249]) / 0.747 * 0.747, classes)
    assert below["abstained"] is True

    at_thresh = compute_uncertainty_status(np.array([0.25, 0.25, 0.25]), classes)
    assert at_thresh["abstained"] is False and at_thresh["ambiguous"] is True

    clear = compute_uncertainty_status(np.array([0.55, 0.30, 0.15]), classes)
    assert clear["uncertainty_status"] == "confident_experimental"

    df = generate_synthetic_survey_dataset(n_samples=60, seed=42)
    bundle = train_candidate_model(df, algorithm="logistic_regression", seed=42)
    df10 = adapt_survey_payload("STEM", [5] * 10)
    factors = explain_logistic_regression_prediction(bundle, df10, 0, category="STEM", top_k=14)
    returned_feats = {f["feature"] for f in factors}
    assert returned_feats.isdisjoint({"q11", "q12", "q13", "q14"})


def test_e2e_recommend_10q_and_14q_and_cwi_boundaries(monkeypatch):
    import app as module
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    monkeypatch.setattr(module, "cwi_model", None)
    module.app.config.update(TESTING=True)

    with module.app.test_client() as client, patch("app.get_user_by_token", return_value={"id": 1, "email": "e2e@example.com"}):
        headers = {"Authorization": "Bearer e2e-token"}
        for cat in ("STEM", "CREATIVE", "FINANCE", "MEDICAL"):
            for n_q in (10, 14):
                res = client.post("/recommend", json={"category": cat, "answers": [4] * n_q}, headers=headers)
                assert res.status_code == 200
                assert res.json["recommendation"]["decision_source"] == "RULE"
                assert len(res.json["recommendations"]["careers"]) > 0
                assert isinstance(res.json["recommendations"]["career_exams"], dict)
                assert isinstance(res.json["recommendations"]["career_colleges"], dict)

        # Deterministic CWI bounds & repeatability without cwi_model
        low = client.post("/api/cwi", json={"career": "Doctor", "category": "MEDICAL", "interest": 0, "skill": 0, "academics": 0, "personality": 0, "demand": 0})
        high = client.post("/api/cwi", json={"career": "Doctor", "category": "MEDICAL", "interest": 100, "skill": 100, "academics": 100, "personality": 100, "demand": 100})
        assert low.status_code == 200 and low.json["cwi"] == 0.0
        assert high.status_code == 200 and high.json["cwi"] == 100.0
        assert client.post("/api/cwi", json={"career": "Doctor", "category": "MEDICAL", "interest": -1, "skill": 50, "academics": 50, "personality": 50, "demand": 50}).status_code == 400
