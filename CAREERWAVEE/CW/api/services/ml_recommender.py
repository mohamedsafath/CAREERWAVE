"""Category-aware survey inference & safe experimental model loading."""
import hashlib
import json
import logging
import math
import os
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from ml.explainability import (
    compute_uncertainty_status,
    explain_logistic_regression_prediction,
)
from ml.feature_adapter import adapt_survey_payload
from ml.feature_schema import SCHEMA_VERSION
from services.career_contracts import is_career_allowed_for_category, try_normalize_category

_logger = logging.getLogger(__name__)
_API_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = Path(__file__).resolve().parents[4]
_SURVEY_PATH = Path(__file__).resolve().parent / "xgb_recommendation_10000_model.pkl"
_REGISTRY_PATH = _API_DIR / "models" / "model_registry.json"
_FEATURES = ["cat_enc", "q1", "q2", "q3", "q4", "q5", "score"]
_CATEGORIES = {"STEM": "STEM", "CREATIVE": "Creative", "FINANCE": "Finance"}
_ALLOWED_EXP_STATUSES = {"experimental", "evaluated_synthetic", "evaluated_real_world", "approved"}

_experimental_cache: dict[str, Any] = {}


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


def load_experimental_logistic_regression(
    *,
    registry_path: Path = _REGISTRY_PATH,
    repo_root: Path = _REPO_ROOT,
    model_key: str = "survey_classifier_logistic_regression",
    version: str = "survey-v1",
) -> tuple[dict[str, Any] | None, str]:
    """Safely load checksum-verified experimental Logistic Regression bundle from registry."""
    cache_key = f"{registry_path}:{model_key}:{version}"
    if cache_key in _experimental_cache:
        return _experimental_cache[cache_key], "ok"

    if not registry_path.is_file():
        return None, "registry_missing"

    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        ver_meta = registry.get(model_key, {}).get("versions", {}).get(version)
        if not isinstance(ver_meta, dict):
            return None, "registry_entry_missing"

        status = ver_meta.get("status", "")
        if status not in _ALLOWED_EXP_STATUSES:
            return None, f"unsupported_status:{status}"

        if ver_meta.get("feature_schema_version") != SCHEMA_VERSION:
            return None, "incompatible_feature_schema"

        rel_path = ver_meta.get("path", "")
        expected_sha = ver_meta.get("sha256", "")
        if not rel_path or not expected_sha:
            return None, "missing_path_or_checksum"

        resolved = (repo_root / rel_path).resolve()
        if not resolved.is_relative_to(repo_root.resolve()):
            return None, "invalid_artifact_path"
        if not resolved.is_file():
            return None, "artifact_missing"

        actual_sha = hashlib.sha256(resolved.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            return None, "checksum_mismatch"

        bundle = joblib.load(resolved)
        if not isinstance(bundle, dict) or "pipeline" not in bundle or "label_encoder" not in bundle:
            return None, "invalid_bundle_structure"
        if bundle.get("feature_schema_version") != SCHEMA_VERSION:
            return None, "bundle_schema_mismatch"

        bundle_with_meta = {
            **bundle,
            "model_version": version,
            "dataset_provenance": ver_meta.get("dataset_provenance", "SYNTHETIC_RULE_APPROXIMATION"),
            "artifact_sha256": actual_sha,
        }
        _experimental_cache[cache_key] = bundle_with_meta
        return bundle_with_meta, "ok"
    except Exception as exc:
        _logger.warning("Experimental model load failed: %s", exc)
        return None, "load_error"


def predict_experimental_with_explanation(answers, category=None) -> dict[str, Any]:
    """Run safe, explainable experimental Logistic Regression inference when enabled and available."""
    bundle, load_status = load_experimental_logistic_regression()
    if bundle is None:
        return {
            "enabled": True,
            "available": False,
            "status": load_status,
            "predicted_career": None,
            "experimental_probability": None,
            "disclaimer": "Experimental ML artifact unavailable; authoritative rule-based guidance is active.",
        }

    try:
        input_df = adapt_survey_payload(category, answers)
    except ValueError as exc:
        return {
            "enabled": True,
            "available": False,
            "status": f"invalid_input:{exc}",
            "predicted_career": None,
            "experimental_probability": None,
            "disclaimer": "Survey input could not be adapted to experimental model schema.",
        }

    canonical_cat = str(input_df["category"].iloc[0])
    pipeline = bundle["pipeline"]
    le = bundle["label_encoder"]
    proba = pipeline.predict_proba(input_df)[0]
    classes = [str(c) for c in le.classes_]

    uncertainty = compute_uncertainty_status(proba, classes)
    top_idx = int(proba.argmax())
    predicted_career = classes[top_idx]

    if not is_career_allowed_for_category(predicted_career, canonical_cat):
        uncertainty["abstained"] = True
        uncertainty["uncertainty_status"] = "abstained_category_mismatch"

    factors = explain_logistic_regression_prediction(
        bundle,
        input_df,
        top_idx,
        category=canonical_cat,
    )

    return {
        "enabled": True,
        "available": True,
        "status": "ok",
        "model_version": bundle.get("model_version", "survey-v1"),
        "algorithm": bundle.get("algorithm", "logistic_regression"),
        "dataset_provenance": bundle.get("dataset_provenance", "SYNTHETIC_RULE_APPROXIMATION"),
        "predicted_career": None if uncertainty["abstained"] else predicted_career,
        "raw_predicted_career": predicted_career,
        "experimental_probability": uncertainty["top_probability"],
        "probability_note": "Experimental model class probability on synthetic-trained schema; NOT probability of career success.",
        "uncertainty_status": uncertainty["uncertainty_status"],
        "abstained": uncertainty["abstained"],
        "ambiguous": uncertainty["ambiguous"],
        "top_alternatives": uncertainty["top_alternatives"],
        "contributing_factors": factors,
        "disclaimer": "Experimental synthetic-trained prediction for exploration only; authoritative rule-based guidance governs.",
    }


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
