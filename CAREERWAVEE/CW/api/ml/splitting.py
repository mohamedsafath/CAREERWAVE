"""Leakage-resistant deterministic dataset splitting for CareerWave ML pipelines."""

from __future__ import annotations

import hashlib
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from ml.feature_schema import FEATURE_COLUMNS, TARGET_COLUMN


def compute_feature_group_ids(df: pd.DataFrame, group_col: Optional[str] = None) -> pd.Series:
    """Return group IDs for splitting (existing group_col or deterministic feature-vector hash)."""
    if group_col and group_col in df.columns:
        return df[group_col].astype(str)

    cols = [c for c in FEATURE_COLUMNS if c in df.columns]

    def _hash_row(row: pd.Series) -> str:
        payload = "|".join(f"{c}={row[c]}" for c in cols)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    return df.apply(_hash_row, axis=1)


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
        "train_groups": len(groups_train),
        "val_groups": len(groups_val),
        "test_groups": len(groups_test),
        "overlap_count": 0,
    }
    return df_train, df_val, df_test, split_meta
