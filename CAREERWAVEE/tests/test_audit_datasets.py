"""Tests for scripts/audit_datasets.py using small synthetic fixtures."""

from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_datasets import audit_dataframe, audit_directory, compare_datasets


def test_audit_dataframe_detects_duplicates_and_ranges():
    df = pd.DataFrame([
        {"category": "STEM", "q1": 5, "q2": 4, "q3": 5, "q4": 3, "q5": 4, "recommended_career": "Engineer"},
        {"category": "STEM", "q1": 5, "q2": 4, "q3": 5, "q4": 3, "q5": 4, "recommended_career": "Engineer"},
        {"category": "STEM", "q1": 6, "q2": 4, "q3": 5, "q4": 3, "q5": 4, "recommended_career": "Data Scientist"},
    ])
    report = audit_dataframe(df, name="synthetic_test")
    assert report["rows"] == 3
    assert report["columns"] == 7
    assert report["exact_duplicate_rows"] == 1
    assert report["column_summaries"]["q1"]["out_of_1_5_range"] == 1
    assert report["class_balance"]["recommended_career"]["n_classes"] == 2
    assert any("duplicate" in w.lower() for w in report["warnings"])
    assert any("outside [1, 5]" in w for w in report["warnings"])


def test_compare_datasets_identifies_differences():
    df1 = pd.DataFrame([{"category": "STEM", "q1": 5, "recommended_career": "Engineer"}])
    df2 = pd.DataFrame([
        {"category": "STEM", "q1": 5, "recommended_career": "Engineer"},
        {"category": "Finance", "q1": 4, "recommended_career": "Accountant"},
    ])
    diff = compare_datasets(df1, df2)
    assert diff["identical"] is False
    assert diff["primary_shape"] == [1, 3]
    assert diff["backup_shape"] == [2, 3]
    assert diff["overlapping_exact_rows_count"] == 1


def test_audit_directory_missing_and_csv(tmp_path):
    missing = audit_directory(tmp_path / "does_not_exist")
    assert missing["status"] == "missing_directory"
    assert missing["datasets"] == []

    csv_path = tmp_path / "sample.csv"
    pd.DataFrame([{"category": "STEM", "q1": 3, "cwi": 75.0}]).to_csv(csv_path, index=False)
    res = audit_directory(tmp_path)
    assert res["status"] == "ok"
    assert res["dataset_count"] == 1
    assert len(res["datasets"][0]["sha256"]) == 64
