"""Category-aware survey inference; never fabricate full-profile features."""
import logging
import math
import os
import pandas as pd
import joblib
from pathlib import Path

from services.career_contracts import try_normalize_category

_logger = logging.getLogger(__name__)
_SURVEY_PATH = Path(__file__).resolve().parent / "xgb_recommendation_10000_model.pkl"
_FEATURES = ["cat_enc", "q1", "q2", "q3", "q4", "q5", "score"]
_CATEGORIES = {"STEM": "STEM", "CREATIVE": "Creative", "FINANCE": "Finance"}


def experimental_ml_enabled() -> bool:
    """Return True only when unvalidated experimental ML inference is explicitly opted in."""
    return os.getenv("CAREERWAVE_EXPERIMENTAL_ML", "false").strip().lower() in ("1", "true", "yes", "on")


def _load_survey():
    if not _SURVEY_PATH.is_file():
        return None
    try:
        bundle = joblib.load(_SURVEY_PATH)
        model = bundle["model"]
        if list(model.feature_names_in_) != _FEATURES:
            raise ValueError("Unexpected survey feature schema")
        if not set(_CATEGORIES.values()).issubset(set(bundle["category_encoder"].classes_)):
            raise ValueError("Unexpected survey categories")
        if len(model.classes_) != len(bundle["label_encoder"].classes_):
            raise ValueError("Survey label encoder does not match model")
        return bundle
    except Exception as exc:
        _logger.warning("Survey model unavailable: %s", exc)
        return None


_survey = _load_survey()


def survey_model_available():
    return _survey is not None


def predict_role_with_confidence(answers, category=None, score=None):
    """Predict from the recovered seven-feature model when inputs are supported.

    The separate 42-feature career bundle is intentionally not used here:
    five survey answers cannot supply its complete feature schema.
    A missing/unsupported category falls back to the rule engine.
    """
    canonical = try_normalize_category(category)
    mapped = _CATEGORIES.get(canonical or "")
    if _survey is None or mapped is None or not isinstance(answers, (list, tuple)) or len(answers) != 5:
        return "Unknown", 0.0
    try:
        values = [float(a) for a in answers]
        score = float(score)
        if not all(math.isfinite(v) and 1 <= v <= 5 for v in [*values, score]):
            return "Unknown", 0.0
        category_encoded = int(_survey["category_encoder"].transform([mapped])[0])
        frame = pd.DataFrame([[category_encoded, *values, score]], columns=_FEATURES)
        model = _survey["model"]
        encoded = int(model.predict(frame)[0])
        role = str(_survey["label_encoder"].inverse_transform([encoded])[0])
        confidence = float(max(model.predict_proba(frame)[0]))
        if not math.isfinite(confidence):
            return "Unknown", 0.0
        return role, max(0.0, min(1.0, confidence))
    except Exception as exc:
        _logger.warning("Survey prediction failed: %s", exc)
        return "Unknown", 0.0


def predict_role(answers, category=None, score=None):
    return predict_role_with_confidence(answers, category=category, score=score)[0]
