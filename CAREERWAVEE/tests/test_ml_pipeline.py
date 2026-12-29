"""Offline unit and smoke tests for CareerWave's reproducible ML training & evaluation pipeline."""

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

API_DIR = Path(__file__).resolve().parents[1] / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.data_preparation import generate_synthetic_survey_dataset, load_and_prepare_dataset
from ml.dataset_validation import DatasetValidationError, validate_dataframe
from ml.evaluation import evaluate_classifier, evaluate_regressor
from ml.feature_schema import CANONICAL_TAXONOMY, FEATURE_COLUMNS, SCHEMA_VERSION
from ml.registry import load_registry, promote_model, register_experimental_model
from ml.splitting import compute_feature_group_ids, leakage_resistant_split
from ml.training import save_experimental_artifact, train_candidate_model
from retrain_pipeline import run_training_pipeline


def test_deterministic_synthetic_generation_and_schema():
    df1 = generate_synthetic_survey_dataset(n_samples=120, seed=42)
    df2 = generate_synthetic_survey_dataset(n_samples=120, seed=42)
    assert df1.equals(df2)
    report = validate_dataframe(df1, require_optional_questions=True)
    assert report["valid"] is True
    assert report["schema_version"] == SCHEMA_VERSION
    assert set(report["category_counts"].keys()) == {"STEM", "CREATIVE", "FINANCE", "MEDICAL"}
    expected_classes = {c for careers in CANONICAL_TAXONOMY.values() for c in careers}
    assert set(report["class_counts"].keys()) == expected_classes


def test_validation_rejects_demographics_and_leakage():
    df = generate_synthetic_survey_dataset(n_samples=40, seed=7)
    with pytest.raises(DatasetValidationError, match="demographic"):
        bad = df.copy()
        bad["gender_x"] = "Female"
        validate_dataframe(bad)

    with pytest.raises(DatasetValidationError, match="leaky"):
        bad = df.copy()
        bad["score"] = 4.5
        validate_dataframe(bad)

    with pytest.raises(DatasetValidationError, match="category-career"):
        bad = df.copy()
        bad.loc[0, "category"] = "MEDICAL"
        bad.loc[0, "recommended_career"] = "Software Engineer"
        validate_dataframe(bad)


def test_deduplication_conflict_removal_and_zero_group_overlap(tmp_path):
    df = generate_synthetic_survey_dataset(n_samples=160, seed=11)
    # Inject exact duplicate and conflicting label row
    dup_row = df.iloc[[0]].copy()
    conflict_row = df.iloc[[1]].copy()
    conflict_row["recommended_career"] = (
        "AI Engineer" if conflict_row["recommended_career"].iloc[0] != "AI Engineer" else "Data Scientist"
    )
    if conflict_row["category"].iloc[0] != "STEM":
        conflict_row["category"] = "STEM"
        df.loc[1, "category"] = "STEM"
        df.loc[1, "recommended_career"] = "Data Scientist"
        conflict_row["recommended_career"] = "AI Engineer"

    raw = pd.concat([df, dup_row, conflict_row], ignore_index=True)
    csv_path = tmp_path / "raw_survey.csv"
    raw.to_csv(csv_path, index=False)

    prep_df, prep_report = load_and_prepare_dataset(csv_path)
    assert prep_report["exact_duplicates_removed"] >= 1
    assert prep_report["conflicting_rows_removed"] >= 2

    train_df, val_df, test_df, split_meta = leakage_resistant_split(prep_df, seed=11)
    assert split_meta["overlap_count"] == 0
    g_train = set(compute_feature_group_ids(train_df))
    g_val = set(compute_feature_group_ids(val_df))
    g_test = set(compute_feature_group_ids(test_df))
    assert not (g_train & g_val)
    assert not (g_train & g_test)
    assert not (g_val & g_test)


def test_smoke_training_evaluation_and_promotion_gates(tmp_path):
    df = generate_synthetic_survey_dataset(n_samples=200, seed=42)
    csv_path = tmp_path / "smoke_survey.csv"
    df.to_csv(csv_path, index=False)

    registry_path = tmp_path / "model_registry.json"
    summary = run_training_pipeline(
        csv_path,
        algorithms=("dummy", "logistic_regression"),
        seed=42,
        artifacts_dir=tmp_path / "artifacts",
        eval_dir=tmp_path / "eval",
        registry_path=registry_path,
        version_tag="smoke-v1",
        register=True,
    )
    assert summary["promoted"] is False
    reg = load_registry(registry_path)
    assert "survey_classifier_logistic_regression" in reg
    ver = reg["survey_classifier_logistic_regression"]["versions"]["smoke-v1"]
    assert ver["active"] is False
    assert ver["evaluation_status"] == "evaluated_synthetic"
    assert len(ver["sha256"]) == 64

    # Promotion must fail without explicit approval and on synthetic-only evaluation
    with pytest.raises(PermissionError):
        promote_model("survey_classifier_logistic_regression", "smoke-v1", explicit_approval=False, registry_path=registry_path)
    with pytest.raises(ValueError, match="synthetic"):
        promote_model("survey_classifier_logistic_regression", "smoke-v1", explicit_approval=True, registry_path=registry_path)


def test_failed_training_does_not_corrupt_registry(tmp_path):
    registry_path = tmp_path / "model_registry.json"
    with pytest.raises(ValueError):
        register_experimental_model(
            "broken_model",
            "v1",
            artifact_path="none.pkl",
            sha256="",
            algorithm="xgboost",
            feature_schema_version=SCHEMA_VERSION,
            dataset_fingerprint="abc",
            dataset_provenance="SYNTHETIC",
            training_config={},
            evaluation_report={"metrics": {}},
            registry_path=registry_path,
        )
    assert not registry_path.exists()


def test_regressor_evaluation_helper():
    from sklearn.dummy import DummyRegressor
    X = pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]})
    y = np.array([50.0, 60.0, 70.0, 80.0])
    reg = DummyRegressor(strategy="mean").fit(X, y)
    rep = evaluate_regressor(
        reg, X, y,
        dataset_provenance="SYNTHETIC",
        dataset_sha256="0" * 64,
        algorithm="dummy_mean",
    )
    assert rep["prediction_range"]["all_finite"] is True
    assert rep["metrics"]["rmse"] > 0
