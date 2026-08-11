# Random Forest model helpers for category-aware fit score
import os
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from pathlib import Path
from .model_registry import get_active_model_path

_FALLBACK = Path(__file__).resolve().parent / 'rf_cwi_pipeline.pkl'
MODEL_PATH = str(get_active_model_path("rf_cwi_pipeline", _FALLBACK))


def build_random_forest_pipeline():
    preprocessor = ColumnTransformer(
        transformers=[
            ('category', OneHotEncoder(handle_unknown='ignore'), ['category'])
        ],
        remainder='passthrough'
    )

    return Pipeline(
        steps=[
            ('preprocessor', preprocessor),
            ('regressor', RandomForestRegressor(n_estimators=300, random_state=42))
        ]
    )


def train_random_forest(feature_frame, target_series):
    model = build_random_forest_pipeline()
    model.fit(feature_frame, target_series)
    joblib.dump(model, MODEL_PATH)
    print(f"Random Forest model saved to {MODEL_PATH}")
    return model


def load_random_forest():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH)
    raise FileNotFoundError(f"Random Forest model not found at {MODEL_PATH}")
