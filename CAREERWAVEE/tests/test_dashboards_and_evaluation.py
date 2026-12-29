"""Tests for held-out evaluation isolation, split manifests, and restored analytics dashboards."""

from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.data_preparation import generate_synthetic_survey_dataset
from ml.splitting import compute_feature_group_ids, filter_split_from_manifest, leakage_resistant_split, save_split_manifest


def test_imputation_aware_group_ids_match():
    df_full = generate_synthetic_survey_dataset(n_samples=20, seed=42)
    df_full.loc[0, ["q11", "q12", "q13", "q14"]] = [3, 3, 3, 3]
    df_nan = df_full.copy()
    df_nan.loc[0, ["q11", "q12", "q13", "q14"]] = np.nan
    assert compute_feature_group_ids(df_full).iloc[0] == compute_feature_group_ids(df_nan).iloc[0]


def test_split_manifest_fingerprint_and_isolation(tmp_path):
    df = generate_synthetic_survey_dataset(n_samples=160, seed=42)
    train_df, val_df, test_df, meta = leakage_resistant_split(df, test_size=0.2, val_size=0.15, seed=42)
    manifest = save_split_manifest(meta, dataset_sha256="abc123", manifest_path=tmp_path / "manifest.json")

    filtered = filter_split_from_manifest(df, dataset_sha256="abc123", manifest_path=manifest, split_name="held_out_test")
    assert len(filtered) == len(test_df)
    assert set(compute_feature_group_ids(filtered)).isdisjoint(set(compute_feature_group_ids(train_df)))

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        filter_split_from_manifest(df, dataset_sha256="wrong_hash", manifest_path=manifest, split_name="held_out_test")


def test_evaluate_models_cli_refuses_unsplit_by_default(tmp_path):
    csv_path = tmp_path / "data.csv"
    generate_synthetic_survey_dataset(n_samples=40, seed=42).to_csv(csv_path, index=False)
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "evaluate_models.py"), "--model", "dummy.pkl", "--dataset", str(csv_path)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0


def test_cwi_and_master_dashboards_return_labeled_demo_data(monkeypatch):
    import app as module
    module.app.config.update(TESTING=True)
    module._dashboard_ttl_cache.delete("dashboard:cwi")
    module._dashboard_ttl_cache.delete("dashboard:master")

    with module.app.test_client() as client:
        cwi_res = client.get("/api/cwi-dashboard?force_refresh=true")
        assert cwi_res.status_code == 200
        assert cwi_res.json["is_demo_data"] is True
        assert cwi_res.json["data_source"] == "SYNTHETIC_DEMO_AGGREGATE"
        assert "disclaimer" in cwi_res.json
        assert len(cwi_res.json["career_labels"]) > 0
        assert len(cwi_res.json["cwi_avgs"]) == len(cwi_res.json["career_labels"])

        master_res = client.get("/api/master-dashboard?force_refresh=true")
        assert master_res.status_code == 200
        assert master_res.json["is_demo_data"] is True
        assert master_res.json["original_master_dataset_restored"] is False
        assert master_res.json["data_source"] == "SYNTHETIC_DEMO_AGGREGATE"
        assert "category_distribution" in master_res.json
        assert "model_comparison" in master_res.json


def test_dashboards_missing_data_graceful_error(monkeypatch, tmp_path):
    import app as module
    module.app.config.update(TESTING=True)
    module._dashboard_ttl_cache.delete("dashboard:cwi")
    module._dashboard_ttl_cache.delete("dashboard:master")
    monkeypatch.setattr(module, "CWI_DATASET_XLSX_PATH", tmp_path / "missing.xlsx")
    monkeypatch.setattr(module, "CWI_DATASET_CSV_PATH", tmp_path / "missing.csv")
    monkeypatch.setattr(module, "CWI_DASHBOARD_FIXTURE_PATH", tmp_path / "missing_cwi.json")
    monkeypatch.setattr(module, "MASTER_DASHBOARD_FIXTURE_PATH", tmp_path / "missing_master.json")
    monkeypatch.setattr(module, "get_latest_dashboard_snapshot", lambda key: None)

    with module.app.test_client() as client:
        assert client.get("/api/cwi-dashboard?force_refresh=true").status_code == 503
        assert client.get("/api/master-dashboard?force_refresh=true").status_code == 404
