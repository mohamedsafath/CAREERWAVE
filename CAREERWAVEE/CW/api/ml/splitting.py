"""Leakage-resistant deterministic dataset splitting for CareerWave ML pipelines."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from ml.feature_schema import ALL_NUMERIC_FEATURES, FEATURE_COLUMNS, TARGET_COLUMN


def compute_feature_group_ids(df: pd.DataFrame, group_col: Optional[str] = None) -> pd.Series:
    """Return group IDs for splitting, accounting for optional-feature imputation."""
    if group_col and group_col in df.columns:
        return df[group_col].astype(str)

    cols = [c for c in FEATURE_COLUMNS if c in df.columns]
    norm_df = df[cols].copy()
    for col in ALL_NUMERIC_FEATURES:
        if col in norm_df.columns:
            norm_df[col] = pd.to_numeric(norm_df[col], errors="coerce").fillna(3.0).astype(float)

    def _hash_row(row: pd.Series) -> str:
        payload = "|".join(f"{c}={row[c]}" for c in cols)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    return norm_df.apply(_hash_row, axis=1)


def leakage_resistant_split(
    df: pd.DataFrame,
    *,
    test_size: float = 0.2,
    val_size: float = 0.15,
    seed: int = 42,
    group_col: Optional[str] = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Split df into train/val/test with zero group overlap across splits."""
    if len(df) < 10:
        raise ValueError(f"Insufficient samples ({len(df)}) for train/val/test splitting.")
    if not (0.05 <= test_size <= 0.4) or not (0.05 <= val_size <= 0.4) or (test_size + val_size >= 0.8):
        raise ValueError("Invalid test_size / val_size configuration.")

    groups = compute_feature_group_ids(df, group_col=group_col)
    y = df[TARGET_COLUMN].astype(str)

    n_splits_test = max(2, int(round(1.0 / test_size)))
    sgkf_test = StratifiedGroupKFold(n_splits=n_splits_test, shuffle=True, random_state=seed)
    trainval_idx, test_idx = next(sgkf_test.split(df, y, groups))

    df_trainval = df.iloc[trainval_idx].reset_index(drop=True)
    df_test = df.iloc[test_idx].reset_index(drop=True)
    groups_tv = groups.iloc[trainval_idx].reset_index(drop=True)
    groups_test = set(groups.iloc[test_idx].tolist())

    rel_val = val_size / (1.0 - test_size)
    n_splits_val = max(2, int(round(1.0 / rel_val)))
    sgkf_val = StratifiedGroupKFold(n_splits=n_splits_val, shuffle=True, random_state=seed + 1)
    train_idx, val_idx = next(sgkf_val.split(df_trainval, df_trainval[TARGET_COLUMN].astype(str), groups_tv))

    df_train = df_trainval.iloc[train_idx].reset_index(drop=True)
    df_val = df_trainval.iloc[val_idx].reset_index(drop=True)
    groups_train = set(groups_tv.iloc[train_idx].tolist())
    groups_val = set(groups_tv.iloc[val_idx].tolist())

    if (groups_train & groups_val) or (groups_train & groups_test) or (groups_val & groups_test):
        raise RuntimeError("Group leakage detected across train/val/test splits.")

    split_meta = {
        "seed": seed,
        "group_strategy": group_col if (group_col and group_col in df.columns) else "feature_vector_sha256",
        "train_rows": int(len(df_train)),
        "val_rows": int(len(df_val)),
        "test_rows": int(len(df_test)),
        "train_groups": sorted(groups_train),
        "val_groups": sorted(groups_val),
        "test_groups": sorted(groups_test),
        "train_group_count": len(groups_train),
        "val_group_count": len(groups_val),
        "test_group_count": len(groups_test),
        "overlap_count": 0,
    }
    return df_train, df_val, df_test, split_meta


def save_split_manifest(
    split_meta: dict[str, Any],
    *,
    dataset_sha256: str,
    manifest_path: Path,
) -> Path:
    """Persist reproducible partition group hashes and dataset fingerprint."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "dataset_sha256": dataset_sha256,
        **split_meta,
    }
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return manifest_path


def filter_split_from_manifest(
    df: pd.DataFrame,
    *,
    dataset_sha256: str,
    manifest_path: Path,
    split_name: str = "held_out_test",
    group_col: Optional[str] = None,
) -> pd.DataFrame:
    """Verify dataset fingerprint and return only rows belonging to the requested split."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Split manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("dataset_sha256") != dataset_sha256:
        raise ValueError(
            f"Dataset SHA-256 mismatch against split manifest: "
            f"expected {manifest.get('dataset_sha256')}, got {dataset_sha256}."
        )
    key_map = {
        "train": "train_groups",
        "validation": "val_groups",
        "held_out_test": "test_groups",
    }
    if split_name not in key_map:
        raise ValueError(f"Unsupported split_name '{split_name}'. Choose from {list(key_map)}.")
    allowed_groups = set(manifest.get(key_map[split_name], []))
    row_groups = compute_feature_group_ids(df, group_col=group_col)
    filtered = df.loc[row_groups.isin(allowed_groups)].reset_index(drop=True)
    if filtered.empty:
        raise ValueError(f"No rows matched split '{split_name}' in manifest {manifest_path}.")
    return filtered
