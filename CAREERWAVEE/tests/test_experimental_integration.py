"""Tests for survey feature adapter, safe experimental ML loading, explainability, and fairness."""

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
from ml.explainability import compute_uncertainty_status
from ml.feature_adapter import adapt_survey_payload
from ml.feature_schema import FEATURE_COLUMNS, SCHEMA_VERSION
from ml.training import train_candidate_model
from services import ml_recommender as ml
from services.unified_decision_engine import _compute_bundle_cached, get_final_recommendation


def test_feature_adapter_valid_and_missing_optional():
    for cat in ("STEM", "creative", " Finance ", "MEDICAL"):
        df10 = adapt_survey_payload(cat, [4] * 10)
        assert list(df10.columns) == list(FEATURE_COLUMNS)
        assert df10["q10"].iloc[0] == 4.0
        assert np.isnan(df10["q11"].iloc[0])
        assert np.isnan(df10["q14"].iloc[0])

        df14 = adapt_survey_payload(cat, [5] * 14)
        assert df14["q14"].iloc[0] == 5.0


@pytest.mark.parametrize("cat,answers", [
    ("INVALID", [3] * 10),
    ("STEM", [3] * 9),
    ("STEM", [3] * 15),
    ("STEM", [6] + [3] * 9),
    ("STEM", [0] + [3] * 9),
    ("STEM", [float("nan")] + [3] * 9),
    ("STEM", [True] + [3] * 9),
])
def test_feature_adapter_rejects_invalid_inputs(cat, answers):
    with pytest.raises(ValueError):
        adapt_survey_payload(cat, answers)


def test_safe_experimental_loader_checks_sha_path_schema_and_status(tmp_path):
    df = generate_synthetic_survey_dataset(n_samples=60, seed=42)
    bundle = train_candidate_model(df, algorithm="logistic_regression", seed=42)
    art_path = tmp_path / "exp.pkl"
    joblib.dump(bundle, art_path)
    sha = hashlib.sha256(art_path.read_bytes()).hexdigest()

    reg_path = tmp_path / "registry.json"

    def _write_reg(status="evaluated_synthetic", schema=SCHEMA_VERSION, path_str="exp.pkl", digest=sha):
        reg_path.write_text(json.dumps({
            "survey_classifier_logistic_regression": {
                "versions": {
                    "survey-v1": {
                        "path": path_str,
                        "sha256": digest,
                        "feature_schema_version": schema,
                        "status": status,
                        "dataset_provenance": "SYNTHETIC_RULE_APPROXIMATION",
                    }
                }
            }
        }), encoding="utf-8")

    ml._experimental_cache.clear()
    _write_reg()
    loaded, status = ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path)
    assert status == "ok" and loaded is not None

    ml._experimental_cache.clear()
    _write_reg(digest="0" * 64)
    loaded, status = ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path)
    assert loaded is None and status == "checksum_mismatch"

    ml._experimental_cache.clear()
    _write_reg(path_str="../outside.pkl")
    loaded, status = ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path)
    assert loaded is None and status == "invalid_artifact_path"

    ml._experimental_cache.clear()
    _write_reg(status="retired")
    loaded, status = ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path)
    assert loaded is None and status == "unsupported_status:retired"

    ml._experimental_cache.clear()
    _write_reg(schema="wrong.schema.v0")
    loaded, status = ml.load_experimental_logistic_regression(registry_path=reg_path, repo_root=tmp_path)
    assert loaded is None and status == "incompatible_feature_schema"


def test_uncertainty_abstention_and_ambiguity():
    classes = ["A", "B", "C"]
    abstain = compute_uncertainty_status(np.array([0.20, 0.40, 0.40])[::-1], classes)
    assert abstain["uncertainty_status"] in ("ambiguous", "confident_experimental")

    low = compute_uncertainty_status(np.array([0.20, 0.20, 0.60]) * 0.3 + 0.05, ["A", "B", "C"])
    assert low["abstained"] is True
    assert low["uncertainty_status"] == "abstained"

    ambig = compute_uncertainty_status(np.array([0.42, 0.38, 0.20]), classes)
    assert ambig["abstained"] is False
    assert ambig["ambiguous"] is True


def test_experimental_integration_guardrails_and_explainability(monkeypatch, tmp_path):
    df = generate_synthetic_survey_dataset(n_samples=80, seed=42)
    bundle = train_candidate_model(df, algorithm="logistic_regression", seed=42)
    bundle["model_version"] = "survey-v1"
    bundle["dataset_provenance"] = "SYNTHETIC_RULE_APPROXIMATION"

    # 1. Disabled by default
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    _compute_bundle_cached.cache_clear()
    rec_off = get_final_recommendation({"category": "STEM", "answers": [5] * 14})
    assert rec_off["decision_source"] == "RULE"
    assert rec_off["experimental_ml"]["status"] == "disabled"

    # 2. Enabled with valid bundle -> rule remains authoritative, explanation populated
    monkeypatch.setenv("CAREERWAVE_EXPERIMENTAL_ML", "true")
    _compute_bundle_cached.cache_clear()
    with patch.object(ml, "load_experimental_logistic_regression", return_value=(bundle, "ok")):
        rec_on = get_final_recommendation({"category": "STEM", "answers": [5, 4, 4, 4, 5, 4, 2, 3, 5, 3, 5, 2, 3, 2]})
    assert rec_on["decision_source"] == "RULE"
    assert rec_on["experimental_ml"]["available"] is True
    assert len(rec_on["experimental_ml"]["contributing_factors"]) > 0
    assert "NOT probability of career success" in rec_on["experimental_ml"]["probability_note"]

    # 3. Enabled with missing artifact -> graceful rule fallback
    _compute_bundle_cached.cache_clear()
    with patch.object(ml, "load_experimental_logistic_regression", return_value=(None, "artifact_missing")):
        rec_missing = get_final_recommendation({"category": "MEDICAL", "answers": [4] * 10})
    assert rec_missing["decision_source"] == "RULE"
    assert rec_missing["experimental_ml"]["available"] is False
    assert rec_missing["experimental_ml"]["status"] == "artifact_missing"


def test_demographic_counterfactual_invariance(monkeypatch):
    monkeypatch.delenv("CAREERWAVE_EXPERIMENTAL_ML", raising=False)
    _compute_bundle_cached.cache_clear()
    base = get_final_recommendation({"category": "STEM", "answers": [4] * 10})
    with_demo = get_final_recommendation({
        "category": "STEM",
        "answers": [4] * 10,
        "gender_x": "Female",
        "family_income_level": "low",
        "region": "Rural",
        "school_type": "government",
        "preferred_language": "Tamil",
    })
    assert base["career"] == with_demo["career"]
    assert base["fit_score"] == with_demo["fit_score"]
