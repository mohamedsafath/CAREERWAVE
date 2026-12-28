#!/usr/bin/env python3
"""Read-only dataset audit utility for locally recovered CareerWave datasets.

Supports CSV and Excel files, computes SHA-256 checksums, column-level quality
metrics, duplicate rates, class distributions, primary-vs-backup comparison, and
leakage/fairness warnings. Never prints row-level records or modifies source files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "recovered" / "CAREERWAVEE" / "data"

SENSITIVE_KEYWORDS = ("gender", "sex", "region", "income", "school_type", "language", "caste", "religion", "email", "phone", "name", "address")
LIKERT_COLS = ("q1", "q2", "q3", "q4", "q5")
TARGET_CANDIDATES = ("recommended_career", "cwi", "career_label", "Careers", "cmeta_career_name")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_dataframe(path: Path) -> tuple[pd.DataFrame, list[str] | None]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path), None
    if suffix in (".xlsx", ".xls"):
        xl = pd.ExcelFile(path)
        sheets = list(xl.sheet_names)
        df = xl.parse(sheets[0]) if sheets else pd.DataFrame()
        return df, sheets
    raise ValueError(f"Unsupported file format: {path.suffix}")


def audit_dataframe(df: pd.DataFrame, name: str = "dataset") -> dict[str, Any]:
    rows, cols = df.shape
    exact_dups = int(df.duplicated().sum())
    feature_cols_no_target = [c for c in df.columns if c not in TARGET_CANDIDATES]
    feature_dups = int(df.duplicated(subset=feature_cols_no_target).sum()) if feature_cols_no_target else 0

    col_summaries: dict[str, Any] = {}
    sensitive_cols: list[str] = []
    warnings: list[str] = []

    for col in df.columns:
        s = df[col]
        null_count = int(s.isna().sum())
        nunique = int(s.nunique(dropna=True))
        entry: dict[str, Any] = {
            "dtype": str(s.dtype),
            "null_count": null_count,
            "null_pct": round((null_count / rows) * 100, 3) if rows else 0.0,
            "nunique": nunique,
        }
        if pd.api.types.is_numeric_dtype(s):
            valid = s.dropna()
            if len(valid) > 0:
                q1, q3 = float(valid.quantile(0.25)), float(valid.quantile(0.75))
                iqr = q3 - q1
                outliers = int(((valid < q1 - 1.5 * iqr) | (valid > q3 + 1.5 * iqr)).sum()) if iqr > 0 else 0
                entry.update({
                    "min": round(float(valid.min()), 4),
                    "max": round(float(valid.max()), 4),
                    "mean": round(float(valid.mean()), 4),
                    "std": round(float(valid.std(ddof=1)), 4) if len(valid) > 1 else 0.0,
                    "iqr_outliers": outliers,
                })
                if col in LIKERT_COLS:
                    out_of_range = int(((valid < 1) | (valid > 5)).sum())
                    entry["out_of_1_5_range"] = out_of_range
                    if out_of_range > 0:
                        warnings.append(f"Column '{col}' has {out_of_range} values outside [1, 5].")
        else:
            vc = s.dropna().astype(str).value_counts().head(15)
            entry["top_values"] = {str(k): int(v) for k, v in vc.items()}

        if any(kw in str(col).lower() for kw in SENSITIVE_KEYWORDS):
            sensitive_cols.append(str(col))

        col_summaries[str(col)] = entry

    targets_found = [c for c in TARGET_CANDIDATES if c in df.columns]
    class_balance: dict[str, Any] = {}
    for t in targets_found:
        if not pd.api.types.is_numeric_dtype(df[t]):
            vc = df[t].dropna().astype(str).value_counts()
            class_balance[t] = {
                "n_classes": int(len(vc)),
                "min_count": int(vc.min()) if len(vc) else 0,
                "max_count": int(vc.max()) if len(vc) else 0,
                "distribution": {str(k): int(v) for k, v in vc.items()},
            }

    if exact_dups > 0:
        warnings.append(
            f"{exact_dups} exact duplicate rows ({round(exact_dups / rows * 100, 2)}% of dataset); "
            "random train/test split risks duplicate leakage across splits."
        )
    if feature_dups > exact_dups:
        warnings.append(
            f"{feature_dups - exact_dups} rows have identical features with differing targets (label ambiguity/contradictions)."
        )
    if sensitive_cols:
        warnings.append(f"Potentially sensitive/demographic columns present: {sensitive_cols}.")

    # Correlation check for numeric target (e.g. CWI)
    for t in targets_found:
        if pd.api.types.is_numeric_dtype(df[t]):
            num_df = df.select_dtypes(include=[np.number])
            corrs = {}
            for nc in num_df.columns:
                if nc != t and num_df[nc].nunique() > 1:
                    val = float(num_df[nc].corr(df[t]))
                    if not np.isnan(val):
                        corrs[str(nc)] = round(val, 4)
            class_balance[t] = {"numeric_correlations": corrs}

    return {
        "name": name,
        "rows": int(rows),
        "columns": int(cols),
        "column_names": [str(c) for c in df.columns],
        "exact_duplicate_rows": exact_dups,
        "feature_duplicate_rows": feature_dups,
        "targets_detected": targets_found,
        "class_balance": class_balance,
        "sensitive_columns": sensitive_cols,
        "warnings": warnings,
        "column_summaries": col_summaries,
    }


def compare_datasets(primary_df: pd.DataFrame, backup_df: pd.DataFrame) -> dict[str, Any]:
    cols_primary = list(primary_df.columns)
    cols_backup = list(backup_df.columns)
    same_columns = cols_primary == cols_backup

    primary_hashes = set(pd.util.hash_pandas_object(primary_df, index=False).tolist()) if same_columns else set()
    backup_hashes = set(pd.util.hash_pandas_object(backup_df, index=False).tolist()) if same_columns else set()

    return {
        "primary_shape": list(primary_df.shape),
        "backup_shape": list(backup_df.shape),
        "same_columns": same_columns,
        "columns_only_in_primary": [c for c in cols_primary if c not in cols_backup],
        "columns_only_in_backup": [c for c in cols_backup if c not in cols_primary],
        "identical": bool(same_columns and primary_df.equals(backup_df)),
        "overlapping_exact_rows_count": int(len(primary_hashes & backup_hashes)) if same_columns else None,
        "primary_categories": (
            {str(k): int(v) for k, v in primary_df["category"].value_counts().items()}
            if "category" in primary_df.columns else {}
        ),
        "backup_categories": (
            {str(k): int(v) for k, v in backup_df["category"].value_counts().items()}
            if "category" in backup_df.columns else {}
        ),
    }


def audit_directory(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, Any]:
    if not data_dir.exists():
        return {"status": "missing_directory", "data_dir": str(data_dir), "datasets": []}

    files = sorted([p for p in data_dir.iterdir() if p.is_file() and p.suffix.lower() in (".csv", ".xlsx", ".xls")])
    datasets_report = []
    loaded: dict[str, pd.DataFrame] = {}

    for path in files:
        df, sheets = _load_dataframe(path)
        loaded[path.name] = df
        summary = audit_dataframe(df, name=path.name)
        summary.update({
            "path": str(path),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "excel_sheets": sheets,
        })
        datasets_report.append(summary)

    comparison = None
    if "recommendation_dataset_10000.csv" in loaded and "recommendation_dataset_10000_backup.csv" in loaded:
        comparison = compare_datasets(
            loaded["recommendation_dataset_10000.csv"],
            loaded["recommendation_dataset_10000_backup.csv"],
        )

    return {
        "status": "ok",
        "data_dir": str(data_dir),
        "dataset_count": len(datasets_report),
        "datasets": datasets_report,
        "recommendation_primary_vs_backup": comparison,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()
    print(json.dumps(audit_directory(args.data_dir), indent=2))


if __name__ == "__main__":
    main()
