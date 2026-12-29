"""Reproducible candidate model training for CareerWave survey recommendation."""

from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, LabelEncoder, OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from ml.feature_schema import (
    ALL_NUMERIC_FEATURES,
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    SCHEMA_VERSION,
    TARGET_COLUMN,
)


def _to_float_array(X: Any) -> np.ndarray:
    """Cast numeric feature block to float64 so SimpleImputer(fill_value=3.0) accepts int64 and float64."""
    return np.asarray(X, dtype=float)


def build_preprocessor() -> ColumnTransformer:
    """Create reproducible preprocessing pipeline (fit only on training data)."""
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    num_pipe = Pipeline([
        ("to_float", FunctionTransformer(_to_float_array)),
        ("imputer", SimpleImputer(strategy="constant", fill_value=3.0)),
        ("scaler", StandardScaler()),
    ])
    return ColumnTransformer(
        transformers=[
            ("cat", cat_pipe, list(CATEGORICAL_FEATURES)),
            ("num", num_pipe, list(ALL_NUMERIC_FEATURES)),
        ],
        remainder="drop",
    )


def build_candidate_estimator(algorithm: str, *, seed: int = 42, params: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    """Instantiate a candidate classifier with deterministic random seed."""
    cfg = dict(params or {})
    if algorithm == "dummy":
        used = {"strategy": cfg.get("strategy", "most_frequent")}
        return DummyClassifier(**used), used
    if algorithm == "logistic_regression":
        used = {"C": cfg.get("C", 1.0), "max_iter": cfg.get("max_iter", 500), "random_state": seed}
        return LogisticRegression(**used), used
    if algorithm == "random_forest":
        used = {
            "n_estimators": cfg.get("n_estimators", 100),
            "max_depth": cfg.get("max_depth", 12),
            "random_state": seed,
            "n_jobs": 1,
        }
        return RandomForestClassifier(**used), used
    if algorithm == "xgboost":
        used = {
            "n_estimators": cfg.get("n_estimators", 150),
            "max_depth": cfg.get("max_depth", 5),
            "learning_rate": cfg.get("learning_rate", 0.1),
            "subsample": cfg.get("subsample", 0.8),
            "colsample_bytree": cfg.get("colsample_bytree", 0.8),
            "eval_metric": "mlogloss",
            "tree_method": "hist",
            "random_state": seed,
            "n_jobs": 1,
        }
        return XGBClassifier(**used), used
    raise ValueError(f"Unsupported candidate algorithm: {algorithm}")


def train_candidate_model(
    df_train: pd.DataFrame,
    *,
    algorithm: str,
    seed: int = 42,
    params: dict[str, Any] | None = None,
    label_encoder: LabelEncoder | None = None,
) -> dict[str, Any]:
    """Fit preprocessing + estimator strictly on df_train."""
    if df_train.empty:
        raise ValueError("Training DataFrame is empty.")

    X_train = df_train[list(FEATURE_COLUMNS)].copy()
    for col in ALL_NUMERIC_FEATURES:
        X_train[col] = X_train[col].astype(float)
    y_raw = df_train[TARGET_COLUMN].astype(str)

    le = label_encoder if label_encoder is not None else LabelEncoder().fit(y_raw)
    y_train = le.transform(y_raw)

    estimator, used_params = build_candidate_estimator(algorithm, seed=seed, params=params)
    pipeline = Pipeline([
        ("preprocessor", build_preprocessor()),
        ("clf", estimator),
    ])
    pipeline.fit(X_train, y_train)

    return {
        "algorithm": algorithm,
        "pipeline": pipeline,
        "label_encoder": le,
        "hyperparameters": used_params,
        "feature_schema_version": SCHEMA_VERSION,
        "feature_columns": list(FEATURE_COLUMNS),
        "classes": [str(c) for c in le.classes_],
        "train_rows": int(len(df_train)),
        "seed": seed,
        "dependency_versions": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def save_experimental_artifact(
    bundle: dict[str, Any],
    output_dir: Path,
    *,
    artifact_name: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist trained experimental bundle and return path + SHA-256."""
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = output_dir / f"{artifact_name}.pkl"
    joblib.dump(bundle, artifact_path)
    sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()

    meta_out = {
        "artifact_path": str(artifact_path),
        "sha256": sha,
        "algorithm": bundle["algorithm"],
        "feature_schema_version": bundle["feature_schema_version"],
        "classes": bundle["classes"],
        "hyperparameters": bundle["hyperparameters"],
        "dependency_versions": bundle["dependency_versions"],
        "created_at": bundle["created_at"],
    }
    if metadata:
        meta_out.update(metadata)

    meta_path = output_dir / f"{artifact_name}.metadata.json"
    meta_path.write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    return meta_out
