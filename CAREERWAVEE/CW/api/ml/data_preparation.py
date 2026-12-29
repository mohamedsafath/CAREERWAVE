"""Deterministic synthetic dataset generation and raw-to-processed data preparation."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.dataset_validation import validate_dataframe
from ml.feature_schema import ALL_NUMERIC_FEATURES, FEATURE_COLUMNS, SCHEMA_VERSION, TARGET_COLUMN
from services.career_contracts import normalize_career_name, normalize_category

# Rule-approximation synthetic archetypes (1-5 Likert scale across q1..q14).
# Explicitly labeled SYNTHETIC_RULE_APPROXIMATION; never represents real student data.
_SYNTHETIC_ARCHETYPES: dict[str, list[tuple[str, list[float]]]] = {
    "STEM": [
        ("Data Scientist",    [5, 4, 4, 4, 5, 4, 2, 3, 5, 3, 5, 2, 3, 2]),
        ("AI Engineer",       [5, 5, 4, 5, 5, 5, 3, 3, 5, 4, 5, 3, 3, 2]),
        ("Software Engineer", [4, 5, 3, 5, 4, 5, 3, 2, 3, 4, 3, 4, 4, 2]),
        ("Robotics Engineer", [4, 5, 4, 4, 4, 4, 5, 4, 4, 4, 4, 3, 2, 2]),
        ("Engineer",          [4, 4, 4, 4, 4, 3, 3, 4, 4, 4, 3, 5, 2, 2]),
    ],
    "CREATIVE": [
        ("Designer",          [4, 5, 5, 4, 4, 3, 3, 4, 2, 4, 2, 3, 2, 4]),
        ("UX Designer",       [3, 4, 4, 5, 4, 3, 2, 4, 2, 4, 1, 3, 1, 5]),
        ("Graphic Designer",  [5, 4, 5, 5, 3, 3, 3, 3, 2, 4, 1, 3, 1, 4]),
        ("Animator",          [5, 5, 5, 5, 3, 2, 4, 3, 2, 4, 2, 2, 2, 3]),
        ("Content Creator",   [3, 4, 4, 4, 5, 5, 5, 4, 4, 4, 3, 2, 2, 3]),
    ],
    "FINANCE": [
        ("Financial Analyst", [5, 5, 5, 4, 5, 4, 2, 3, 4, 3, 5, 3, 3, 4]),
        ("Investment Banker", [4, 5, 5, 4, 5, 5, 4, 5, 5, 4, 5, 2, 3, 4]),
        ("Accountant",        [5, 4, 3, 4, 4, 3, 2, 2, 3, 3, 3, 5, 3, 2]),
        ("CA/CFA",            [5, 5, 4, 5, 5, 4, 2, 3, 5, 3, 4, 5, 3, 3]),
        ("Business Analyst",  [4, 5, 4, 3, 5, 4, 4, 4, 4, 5, 4, 2, 3, 4]),
    ],
    "MEDICAL": [
        ("Doctor",            [5, 5, 5, 4, 5, 5, 5, 5, 4, 4, 4, 4, 2, 3]),
        ("Nurse",             [4, 4, 5, 3, 5, 4, 5, 5, 3, 5, 2, 4, 3, 4]),
        ("Pharmacist",        [4, 4, 3, 5, 4, 5, 3, 4, 4, 3, 2, 2, 2, 2]),
        ("Physiotherapist",   [4, 4, 5, 3, 4, 4, 4, 5, 3, 4, 2, 3, 5, 3]),
        ("Medical Researcher",[5, 5, 3, 5, 4, 5, 3, 3, 5, 4, 3, 2, 2, 3]),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_synthetic_survey_dataset(
    n_samples: int = 240,
    *,
    seed: int = 42,
    include_q11_q14: bool = True,
    noise_std: float = 0.75,
) -> pd.DataFrame:
    """Generate a deterministic, non-demographic synthetic rule-approximation dataset."""
    if n_samples < 20:
        raise ValueError("n_samples must be at least 20 to cover all 20 taxonomy careers.")

    rng = np.random.default_rng(seed)
    all_profiles = [
        (cat, career, np.array(proto, dtype=float))
        for cat, items in _SYNTHETIC_ARCHETYPES.items()
        for career, proto in items
    ]
    rows: list[dict[str, Any]] = []
    q_cols = ALL_NUMERIC_FEATURES if include_q11_q14 else ALL_NUMERIC_FEATURES[:10]

    for idx in range(n_samples):
        cat, career, proto = all_profiles[idx % len(all_profiles)]
        draws = np.clip(np.round(rng.normal(proto[: len(q_cols)], noise_std)), 1, 5).astype(int)
        row: dict[str, Any] = {"category": cat}
        for q_name, val in zip(q_cols, draws):
            row[q_name] = int(val)
        row[TARGET_COLUMN] = career
        row["provenance"] = "SYNTHETIC_RULE_APPROXIMATION"
        rows.append(row)

    df = pd.DataFrame(rows)
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    return df


def load_and_prepare_dataset(
    path: Path,
    *,
    deduplicate: bool = True,
    resolve_conflicts: str = "drop_all",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a raw CSV dataset, validate it, and prepare a deduplicated modeling frame."""
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    raw_df = pd.read_csv(path)
    validation = validate_dataframe(raw_df)

    df = raw_df.copy()
    df["category"] = df["category"].map(lambda c: normalize_category(c, allow_fallback=False))
    df[TARGET_COLUMN] = df[TARGET_COLUMN].map(normalize_career_name)

    for col in ALL_NUMERIC_FEATURES:
        if col not in df.columns:
            df[col] = np.nan

    feature_cols = [c for c in FEATURE_COLUMNS if c in df.columns]
    raw_rows = len(df)
    dups_removed = 0
    conflicts_removed = 0

    if deduplicate:
        before = len(df)
        df = df.drop_duplicates(subset=feature_cols + [TARGET_COLUMN]).reset_index(drop=True)
        dups_removed = before - len(df)

    if resolve_conflicts == "drop_all":
        conflict_mask = df.duplicated(subset=feature_cols, keep=False)
        conflicts_removed = int(conflict_mask.sum())
        if conflicts_removed > 0:
            df = df.loc[~conflict_mask].reset_index(drop=True)

    prep_report = {
        "source_path": str(path),
        "source_sha256": sha256_file(path),
        "schema_version": SCHEMA_VERSION,
        "provenance": str(df["provenance"].iloc[0]) if "provenance" in df.columns and len(df) else "UNKNOWN",
        "raw_rows": raw_rows,
        "prepared_rows": len(df),
        "exact_duplicates_removed": dups_removed,
        "conflicting_rows_removed": conflicts_removed,
        "validation": validation,
    }
    return df, prep_report
