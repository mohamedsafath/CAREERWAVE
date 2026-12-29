"""Genuine held-out evaluation metrics for CareerWave classification and regression models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)

from ml.feature_schema import ALL_NUMERIC_FEATURES, FEATURE_COLUMNS, SCHEMA_VERSION, TARGET_COLUMN


def evaluate_classifier(
    bundle: dict[str, Any],
    df_eval: pd.DataFrame,
    *,
    split_name: str,
    dataset_provenance: str,
    dataset_sha256: str,
    baseline_accuracy: float | None = None,
) -> dict[str, Any]:
    """Compute held-out classification metrics without fabricating or inflating results."""
    if df_eval.empty:
        raise ValueError(f"Evaluation split '{split_name}' is empty.")

    pipeline = bundle["pipeline"]
    le = bundle["label_encoder"]
    X_eval = df_eval[list(FEATURE_COLUMNS)].copy()
    for col in ALL_NUMERIC_FEATURES:
        X_eval[col] = X_eval[col].astype(float)
    y_true_str = df_eval[TARGET_COLUMN].astype(str)
    y_true = le.transform(y_true_str)
    y_pred = pipeline.predict(X_eval)

    all_label_ids = list(range(len(le.classes_)))
    acc = float(accuracy_score(y_true, y_pred))
    macro_p = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    macro_r = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    weighted_p = float(precision_score(y_true, y_pred, average="weighted", zero_division=0))
    weighted_r = float(recall_score(y_true, y_pred, average="weighted", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))

    per_class_raw = classification_report(
        y_true,
        y_pred,
        labels=all_label_ids,
        target_names=[str(c) for c in le.classes_],
        output_dict=True,
        zero_division=0,
    )
    per_class = {
        cls_name: {
            "precision": round(float(per_class_raw[cls_name]["precision"]), 4),
            "recall": round(float(per_class_raw[cls_name]["recall"]), 4),
            "f1_score": round(float(per_class_raw[cls_name]["f1-score"]), 4),
            "support": int(per_class_raw[cls_name]["support"]),
        }
        for cls_name in (str(c) for c in le.classes_)
    }

    cm = confusion_matrix(y_true, y_pred, labels=all_label_ids).tolist()

    per_category: dict[str, Any] = {}
    for cat, subset_idx in df_eval.groupby("category").groups.items():
        pos = df_eval.index.get_indexer(subset_idx)
        yt_cat = y_true[pos]
        yp_cat = y_pred[pos]
        per_category[str(cat)] = {
            "support": int(len(pos)),
            "accuracy": round(float(accuracy_score(yt_cat, yp_cat)), 4),
            "macro_f1": round(float(f1_score(yt_cat, yp_cat, average="macro", zero_division=0)), 4),
        }

    calibration: dict[str, Any] = {"supported": False}
    if hasattr(pipeline, "predict_proba"):
        proba = pipeline.predict_proba(X_eval)
        ll = float(log_loss(y_true, proba, labels=all_label_ids))
        top_conf = np.max(proba, axis=1)
        correct = (y_pred == y_true).astype(float)
        calibration = {
            "supported": True,
            "log_loss": round(ll, 4),
            "mean_confidence": round(float(np.mean(top_conf)), 4),
            "empirical_accuracy": round(acc, 4),
            "confidence_accuracy_gap": round(float(np.mean(top_conf) - acc), 4),
        }

    is_synthetic = "SYNTHETIC" in dataset_provenance.upper()
    return {
        "split": split_name,
        "eval_rows": int(len(df_eval)),
        "dataset_provenance": dataset_provenance,
        "dataset_sha256": dataset_sha256,
        "evaluation_status": "evaluated_synthetic" if is_synthetic else "evaluated_real_world",
        "feature_schema_version": SCHEMA_VERSION,
        "algorithm": bundle["algorithm"],
        "hyperparameters": bundle["hyperparameters"],
        "seed": bundle["seed"],
        "dependency_versions": bundle["dependency_versions"],
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "accuracy": round(acc, 4),
            "macro_precision": round(macro_p, 4),
            "macro_recall": round(macro_r, 4),
            "macro_f1": round(macro_f1, 4),
            "weighted_precision": round(weighted_p, 4),
            "weighted_recall": round(weighted_r, 4),
            "weighted_f1": round(weighted_f1, 4),
            "baseline_accuracy": round(float(baseline_accuracy), 4) if baseline_accuracy is not None else None,
            "accuracy_lift_over_baseline": round(acc - float(baseline_accuracy), 4) if baseline_accuracy is not None else None,
        },
        "calibration": calibration,
        "per_category": per_category,
        "per_class": per_class,
        "confusion_matrix": cm,
        "limitations": (
            "Evaluated on synthetic rule-approximation data; does not establish real-world student suitability."
            if is_synthetic
            else "Evaluated on held-out split; monitor ongoing drift and subgroup fairness."
        ),
    }


def evaluate_regressor(
    model: Any,
    X_eval: pd.DataFrame,
    y_eval: np.ndarray,
    *,
    dataset_provenance: str,
    dataset_sha256: str,
    algorithm: str,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute held-out regression metrics and prediction range checks for experimental CWI comparisons."""
    preds = np.asarray(model.predict(X_eval), dtype=float)
    y_true = np.asarray(y_eval, dtype=float)
    rmse = float(np.sqrt(mean_squared_error(y_true, preds)))
    mae = float(mean_absolute_error(y_true, preds))
    r2 = float(r2_score(y_true, preds)) if len(y_true) > 1 else 0.0
    baseline_pred = np.full_like(y_true, float(np.mean(y_true)))
    baseline_rmse = float(np.sqrt(mean_squared_error(y_true, baseline_pred)))

    return {
        "eval_rows": int(len(y_true)),
        "dataset_provenance": dataset_provenance,
        "dataset_sha256": dataset_sha256,
        "algorithm": algorithm,
        "seed": seed,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2": round(r2, 4),
            "mean_baseline_rmse": round(baseline_rmse, 4),
        },
        "prediction_range": {
            "min": round(float(np.min(preds)), 4),
            "max": round(float(np.max(preds)), 4),
            "all_finite": bool(np.isfinite(preds).all()),
        },
    }
