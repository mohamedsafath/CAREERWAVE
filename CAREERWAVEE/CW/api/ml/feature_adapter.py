"""Production-compatible input adapter between survey payloads and careerwave.survey.v1."""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
import pandas as pd

from ml.feature_schema import ALL_NUMERIC_FEATURES, FEATURE_COLUMNS, SCHEMA_VERSION
from services.career_contracts import try_normalize_category


def adapt_survey_payload(category: Any, answers: Sequence[Any]) -> pd.DataFrame:
    """Validate and adapt (category, 10-14 survey answers) into careerwave.survey.v1 DataFrame.

    Demographic or personal fields are never accepted or passed to the model.
    Missing optional questions (q11..q14) remain NaN for documented pipeline imputation.
    """
    canonical_cat = try_normalize_category(category)
    if canonical_cat is None:
        raise ValueError(f"Unsupported category for {SCHEMA_VERSION}: {category!r}")

    if not isinstance(answers, (list, tuple)) or not (10 <= len(answers) <= 14):
        raise ValueError("Survey answers must be a list of 10 to 14 numeric responses.")

    cleaned_answers: list[float] = []
    for idx, raw_val in enumerate(answers, start=1):
        if raw_val is None or isinstance(raw_val, bool):
            raise ValueError(f"Invalid non-numeric survey answer at q{idx}.")
        try:
            val = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Survey answer q{idx} must be numeric.") from exc
        if not math.isfinite(val) or val < 1.0 or val > 5.0:
            raise ValueError(f"Survey answer q{idx} must be finite and within [1, 5].")
        cleaned_answers.append(val)

    row: dict[str, Any] = {"category": canonical_cat}
    for idx, q_col in enumerate(ALL_NUMERIC_FEATURES):
        row[q_col] = cleaned_answers[idx] if idx < len(cleaned_answers) else np.nan

    return pd.DataFrame([row], columns=list(FEATURE_COLUMNS))
