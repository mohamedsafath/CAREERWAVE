#!/usr/bin/env python3
"""Read-only audit and smoke-test tool for checksum-verified CareerWave ML artifacts.

Verifies SHA-256 checksums before deserializing any pickle file, inspects pipeline
steps, feature schemas, encoders, target classes, and runs bounded synthetic smoke
tests where input contracts are established. Makes no network calls and modifies no
model binaries.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

API_ROOT = Path(__file__).resolve().parents[1] / "CAREERWAVEE" / "CW" / "api"

VERIFIED_ARTIFACTS: dict[str, str] = {
    "models/xgb_cwi/v1/xgb_cwi_pipeline.pkl": "b467ff5d334c451245dc2a91d6ef2fa399979439e5487ab6feca4a62f2cc701b",
    "models/career_model/v1/career_model.pkl": "659d208a84822b8eb9f8a02c2cc1e5a9fd3add093278f0450223149e76ba85c6",
    "services/career_encoder.pkl": "f83b99c1667b18185772e0596c9cd5903d41bfc613af46164be667068efdd716",
    "services/career_cat_encoder.pkl": "2beac14bc7b20e23a11e7f9b62e9cfec398a68ed13db35cc934480fb7e1797c5",
    "services/xgb_recommendation_10000_model.pkl": "7c280c25ff405177e186e81e63e826f0fca240fb40a73590f5410068437719ac",
    "services/xgb_overall_grade_careers_model.pkl": "42cb53cdd435517a2ef0835ea4112b6d5fe654ecddde1a375f9b57c6a7fa1d0f",
}


def _verify_sha256(path: Path, expected_sha: str) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Missing artifact: {path}")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha:
        raise ValueError(f"Checksum mismatch for {path.name}: expected {expected_sha}, got {actual}")
    return actual


def _inspect_estimator(est: Any) -> dict[str, Any]:
    info: dict[str, Any] = {
        "type": f"{type(est).__module__}.{type(est).__name__}",
    }
    for attr in ("n_features_in_", "objective", "n_estimators", "max_depth", "learning_rate"):
        if hasattr(est, attr):
            val = getattr(est, attr)
            info[attr] = int(val) if isinstance(val, (np.integer,)) else (
                float(val) if isinstance(val, (np.floating,)) else val
            )
    if hasattr(est, "feature_names_in_"):
        info["feature_names_in"] = [str(x) for x in est.feature_names_in_]
    if hasattr(est, "classes_"):
        classes = [str(x) if not isinstance(x, (int, np.integer)) else int(x) for x in est.classes_]
        info["n_classes"] = len(classes)
        info["classes_sample"] = classes[:20]
    info["supports_predict_proba"] = hasattr(est, "predict_proba")
    return info


def _inspect_pipeline(pipe: Any) -> dict[str, Any]:
    steps_info = []
    for name, step in getattr(pipe, "steps", []):
        step_entry: dict[str, Any] = {
            "name": name,
            "type": f"{type(step).__module__}.{type(step).__name__}",
        }
        if hasattr(step, "transformers_"):
            transformers = []
            for t_name, t_obj, t_cols in step.transformers_:
                t_info: dict[str, Any] = {
                    "name": t_name,
                    "type": str(type(t_obj).__name__) if t_obj not in ("drop", "passthrough") else str(t_obj),
                    "columns": [str(c) for c in t_cols] if hasattr(t_cols, "__iter__") and not isinstance(t_cols, str) else str(t_cols),
                }
                if hasattr(t_obj, "steps"):
                    t_info["sub_steps"] = [
                        {"name": sn, "type": type(so).__name__, "strategy": getattr(so, "strategy", None)}
                        for sn, so in t_obj.steps
                    ]
                    for _, so in t_obj.steps:
                        if hasattr(so, "categories_"):
                            t_info["ohe_categories"] = [
                                [str(v) for v in cat_arr] for cat_arr in so.categories_
                            ]
                if hasattr(t_obj, "categories_"):
                    t_info["ohe_categories"] = [
                        [str(v) for v in cat_arr] for cat_arr in t_obj.categories_
                    ]
                transformers.append(t_info)
            step_entry["transformers"] = transformers
        elif hasattr(step, "classes_"):
            step_entry["classes_count"] = len(step.classes_)
        else:
            step_entry["estimator"] = _inspect_estimator(step)
        steps_info.append(step_entry)

    out: dict[str, Any] = {"pipeline_steps": steps_info}
    if hasattr(pipe, "feature_names_in_"):
        out["feature_names_in"] = [str(x) for x in pipe.feature_names_in_]
    if hasattr(pipe, "n_features_in_"):
        out["n_features_in"] = int(pipe.n_features_in_)
    return out


def inspect_artifact(rel_path: str, expected_sha: str, api_root: Path = API_ROOT) -> dict[str, Any]:
    path = api_root / rel_path
    sha = _verify_sha256(path, expected_sha)
    obj = joblib.load(path)

    report: dict[str, Any] = {
        "artifact": rel_path,
        "size_bytes": path.stat().st_size,
        "sha256": sha,
        "checksum_verified": True,
        "root_type": f"{type(obj).__module__}.{type(obj).__name__}",
    }

    if isinstance(obj, dict):
        report["bundle_keys"] = {k: f"{type(v).__module__}.{type(v).__name__}" for k, v in obj.items()}
        for k, v in obj.items():
            if hasattr(v, "steps"):
                report[f"key:{k}"] = _inspect_pipeline(v)
            elif hasattr(v, "classes_") and not hasattr(v, "predict"):
                report[f"key:{k}"] = {
                    "n_classes": len(v.classes_),
                    "classes": [str(c) for c in v.classes_],
                }
            elif hasattr(v, "predict"):
                report[f"key:{k}"] = _inspect_estimator(v)
            elif isinstance(v, (list, tuple)):
                report[f"key:{k}"] = {"length": len(v), "values": [str(x) for x in v]}
            elif isinstance(v, (str, int, float, bool)):
                report[f"key:{k}"] = v
    elif hasattr(obj, "steps"):
        report.update(_inspect_pipeline(obj))
    elif hasattr(obj, "classes_") and not hasattr(obj, "predict"):
        report["n_classes"] = len(obj.classes_)
        report["classes"] = [str(c) for c in obj.classes_]
    elif hasattr(obj, "predict"):
        report["estimator"] = _inspect_estimator(obj)

    return report


def run_synthetic_smoke_tests(api_root: Path = API_ROOT) -> dict[str, Any]:
    """Run strictly synthetic smoke tests on verified artifacts."""
    results: dict[str, Any] = {}

    # 1. CWI XGBoost pipeline (11 fields)
    cwi_pipe = joblib.load(api_root / "models/xgb_cwi/v1/xgb_cwi_pipeline.pkl")
    cwi_df = pd.DataFrame([{
        "category": "STEM",
        "q1": 4, "q2": 4, "q3": 5, "q4": 4, "q5": 4,
        "interest_match": 80.0,
        "skill_match": 75.0,
        "academic_score": 82.0,
        "personality_alignment": 78.0,
        "demand_score": 85.0,
    }])
    cwi_pred = float(cwi_pipe.predict(cwi_df)[0])
    results["xgb_cwi_pipeline"] = {
        "synthetic_input": True,
        "prediction": round(cwi_pred, 4),
        "finite": math.isfinite(cwi_pred),
    }

    # 2. Survey recommendation model (7 fields)
    survey_bundle = joblib.load(api_root / "services/xgb_recommendation_10000_model.pkl")
    cat_enc = int(survey_bundle["category_encoder"].transform(["STEM"])[0])
    s_df = pd.DataFrame([[cat_enc, 4.0, 4.0, 5.0, 4.0, 4.0, 4.2]],
                        columns=["cat_enc", "q1", "q2", "q3", "q4", "q5", "score"])
    s_pred = int(survey_bundle["model"].predict(s_df)[0])
    s_prob = float(max(survey_bundle["model"].predict_proba(s_df)[0]))
    s_label = str(survey_bundle["label_encoder"].inverse_transform([s_pred])[0])
    results["xgb_recommendation_10000_model"] = {
        "synthetic_input": True,
        "predicted_label": s_label,
        "max_proba": round(s_prob, 4),
        "finite": math.isfinite(s_prob),
    }

    # 3. Overall grade model (1 field)
    grade_bundle = joblib.load(api_root / "services/xgb_overall_grade_careers_model.pkl")
    g_feats = list(grade_bundle["model"].feature_names_in_)
    g_df = pd.DataFrame([[85.0]], columns=g_feats)
    g_pred = int(grade_bundle["model"].predict(g_df)[0])
    g_label = str(grade_bundle["label_encoder"].inverse_transform([g_pred])[0])
    results["xgb_overall_grade_careers_model"] = {
        "synthetic_input": True,
        "feature_names": g_feats,
        "predicted_label": g_label,
    }

    # 4. 42-feature career_model bundle (inspect schema + synthetic neutral row)
    try:
        career_bundle = joblib.load(api_root / "models/career_model/v1/career_model.pkl")
        pipe = career_bundle["pipeline"] if isinstance(career_bundle, dict) and "pipeline" in career_bundle else career_bundle
        if hasattr(pipe, "feature_names_in_"):
            cols = list(pipe.feature_names_in_)
            num_cols = set()
            cat_vals: dict[str, str] = {}
            pre = None
            if hasattr(pipe, "steps"):
                for _, step_obj in pipe.steps:
                    if hasattr(step_obj, "transformers_"):
                        pre = step_obj
                        break
            if pre is not None:
                for t_name, t_obj, t_cols in pre.transformers_:
                    if t_obj == "drop":
                        continue
                    is_cat = False
                    ohe = None
                    if hasattr(t_obj, "categories_"):
                        is_cat = True
                        ohe = t_obj
                    elif hasattr(t_obj, "steps"):
                        for _, so in t_obj.steps:
                            if hasattr(so, "categories_"):
                                is_cat = True
                                ohe = so
                                break
                    if is_cat:
                        for idx, col_name in enumerate(t_cols):
                            if ohe is not None and idx < len(ohe.categories_) and len(ohe.categories_[idx]) > 0:
                                cat_vals[str(col_name)] = str(ohe.categories_[idx][0])
                            else:
                                cat_vals[str(col_name)] = "Unknown"
                    else:
                        num_cols.update(str(c) for c in t_cols)
            row = {c: (0.0 if c in num_cols else cat_vals.get(c, "Unknown")) for c in cols}
            c_df = pd.DataFrame([row], columns=cols)
            c_pred = pipe.predict(c_df)[0]
            c_proba = float(max(pipe.predict_proba(c_df)[0])) if hasattr(pipe, "predict_proba") else None
            le = career_bundle.get("label_encoder") if isinstance(career_bundle, dict) else None
            c_label = str(le.inverse_transform([int(c_pred)])[0]) if le is not None else str(c_pred)
            results["career_model_v1"] = {
                "synthetic_input": True,
                "feature_count": len(cols),
                "predicted_label": c_label,
                "max_proba": round(c_proba, 4) if c_proba is not None else None,
            }
    except Exception as exc:
        results["career_model_v1"] = {"synthetic_input": True, "error": str(exc)}

    return results


def main() -> None:
    artifacts_report = []
    for rel_path, sha in VERIFIED_ARTIFACTS.items():
        artifacts_report.append(inspect_artifact(rel_path, sha))
    smoke_report = run_synthetic_smoke_tests()
    print(json.dumps({
        "artifacts": artifacts_report,
        "synthetic_smoke_tests": smoke_report,
    }, indent=2))


if __name__ == "__main__":
    main()
