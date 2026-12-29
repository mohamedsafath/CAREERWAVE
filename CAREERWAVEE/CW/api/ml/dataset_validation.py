"""Automated dataset schema, range, leakage, and provenance validation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ml.feature_schema import (
    ALL_NUMERIC_FEATURES,
    FEATURE_COLUMNS,
    OPTIONAL_NUMERIC_FEATURES,
    PROHIBITED_DEMOGRAPHIC_COLUMNS,
    PROHIBITED_LEAKY_COLUMNS,
    REQUIRED_NUMERIC_FEATURES,
    SCHEMA_VERSION,
    TARGET_COLUMN,
)
from services.career_contracts import (
    CANONICAL_CATEGORIES,
    is_career_allowed_for_category,
    normalize_career_name,
    try_normalize_category,
)


class DatasetValidationError(ValueError):
    """Raised when a training or evaluation dataset violates schema or safety contracts."""


def validate_dataframe(
    df: pd.DataFrame,
    *,
    require_optional_questions: bool = False,
    allow_extra_metadata_cols: tuple[str, ...] = ("group_id", "provenance"),
) -> dict[str, Any]:
    """Validate a CareerWave survey dataset against careerwave.survey.v1.

    Fails fast with DatasetValidationError on schema, leakage, or label-category violations.
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        raise DatasetValidationError("Dataset is empty or not a DataFrame.")

    cols = [str(c) for c in df.columns]
    lower_cols = {c.lower(): c for c in cols}

    # Check prohibited demographic & leaky columns first
    found_demo = sorted(c for c in cols if c.lower() in PROHIBITED_DEMOGRAPHIC_COLUMNS)
    if found_demo:
        raise DatasetValidationError(f"Prohibited demographic/PII columns present: {found_demo}")

    found_leaky = sorted(c for c in cols if c.lower() in PROHIBITED_LEAKY_COLUMNS)
    if found_leaky:
        raise DatasetValidationError(f"Prohibited target-derived/leaky columns present: {found_leaky}")

    # Required columns
    required = ["category", *REQUIRED_NUMERIC_FEATURES, TARGET_COLUMN]
    if require_optional_questions:
        required.extend(OPTIONAL_NUMERIC_FEATURES)

    missing = [c for c in required if c not in cols]
    if missing:
        raise DatasetValidationError(f"Missing required columns for {SCHEMA_VERSION}: {missing}")

    allowed_cols = set(FEATURE_COLUMNS) | {TARGET_COLUMN} | set(allow_extra_metadata_cols)
    unexpected = sorted(c for c in cols if c not in allowed_cols)
    if unexpected:
        raise DatasetValidationError(f"Unexpected columns not in {SCHEMA_VERSION}: {unexpected}")

    # Validate category values
    if df["category"].isna().any():
        raise DatasetValidationError("Column 'category' contains null values.")
    norm_cats = df["category"].map(try_normalize_category)
    if norm_cats.isna().any():
        bad = sorted(df.loc[norm_cats.isna(), "category"].astype(str).unique().tolist())[:5]
        raise DatasetValidationError(f"Unsupported category values: {bad}")

    # Validate target labels & category-career consistency
    if df[TARGET_COLUMN].isna().any():
        raise DatasetValidationError(f"Target column '{TARGET_COLUMN}' contains null values.")
    norm_targets = df[TARGET_COLUMN].map(normalize_career_name)
    invalid_combos = [
        (c, t)
        for c, t in zip(norm_cats, norm_targets)
        if not is_career_allowed_for_category(t, c)
    ]
    if invalid_combos:
        raise DatasetValidationError(
            f"Invalid category-career combinations detected (sample: {invalid_combos[:5]})."
        )

    # Validate numeric question ranges [1, 5]
    present_q_cols = [c for c in ALL_NUMERIC_FEATURES if c in cols]
    for col in present_q_cols:
        series = df[col]
        if col in REQUIRED_NUMERIC_FEATURES and series.isna().any():
            raise DatasetValidationError(f"Required question '{col}' contains null values.")
        non_null = series.dropna()
        if not pd.api.types.is_numeric_dtype(non_null):
            try:
                non_null = pd.to_numeric(non_null, errors="raise")
            except Exception as exc:
                raise DatasetValidationError(f"Column '{col}' must be numeric: {exc}") from exc
        vals = non_null.to_numpy(dtype=float)
        if not np.isfinite(vals).all():
            raise DatasetValidationError(f"Column '{col}' contains non-finite values.")
        if ((vals < 1.0) | (vals > 5.0)).any():
            raise DatasetValidationError(f"Column '{col}' contains values outside [1, 5].")

    # Duplicate and conflict analysis (reported explicitly)
    feature_subset = [c for c in FEATURE_COLUMNS if c in cols]
    exact_dups = int(df.duplicated(subset=feature_subset + [TARGET_COLUMN]).sum())
    feature_dups = int(df.duplicated(subset=feature_subset).sum())
    conflicts = max(0, feature_dups - exact_dups)

    cat_counts = {str(k): int(v) for k, v in norm_cats.value_counts().items()}
    class_counts = {str(k): int(v) for k, v in norm_targets.value_counts().items()}
    min_class = min(class_counts.values()) if class_counts else 0
    max_class = max(class_counts.values()) if class_counts else 0

    warnings: list[str] = []
    if exact_dups > 0:
        warnings.append(f"{exact_dups} exact duplicate feature+target rows detected; deduplication required before splitting.")
    if conflicts > 0:
        warnings.append(f"{conflicts} rows share identical features with conflicting career labels.")
    missing_cats = [c for c in CANONICAL_CATEGORIES if cat_counts.get(c, 0) == 0]
    if missing_cats:
        warnings.append(f"Missing canonical categories: {missing_cats}.")
    if min_class > 0 and max_class / min_class > 3.0:
        warnings.append(f"Class imbalance ratio {max_class / min_class:.2f}x exceeds 3.0x.")

    return {
        "valid": True,
        "schema_version": SCHEMA_VERSION,
        "rows": int(len(df)),
        "columns": cols,
        "exact_duplicates": exact_dups,
        "conflicting_label_rows": conflicts,
        "category_counts": cat_counts,
        "class_counts": class_counts,
        "n_classes": len(class_counts),
        "warnings": warnings,
    }
