import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import joblib
import os

from pathlib import Path
from services.model_registry import get_active_model_path

_FALLBACK_MODEL_PATH = Path(__file__).resolve().parent / 'career_model.pkl'
MODEL_PATH = get_active_model_path("career_model", _FALLBACK_MODEL_PATH)
DATA_PATH = os.path.join(os.path.dirname(__file__), '..', 'master_dataset_filled.csv')
ENCODER_PATH = os.path.join(os.path.dirname(__file__), 'career_encoder.pkl')

import logging
_logger = logging.getLogger(__name__)

try:
    if not os.path.exists(MODEL_PATH):
        _logger.info("Training new career model...")
        df = pd.read_csv(DATA_PATH)
        question_cols = [
            'math_score',
            'science_score',
            'computer_score',
            'problem_solving_score',
            'creativity_score'
        ]
        X = df[question_cols]
        y = df['career_label']  # Use career_label, not cmeta_career_name
        
        # Encode career names and save encoder
        le = LabelEncoder()
        y_encoded = le.fit_transform(y)
        joblib.dump(le, ENCODER_PATH)
        
        X_train, X_test, y_train, y_test = train_test_split(X, y_encoded, test_size=0.2, random_state=42)
        model = RandomForestClassifier(n_estimators=100, random_state=42)
        model.fit(X_train, y_train)
        joblib.dump(model, MODEL_PATH)
        _logger.info("Career model trained. Careers: %s", le.classes_)
    else:
        model = joblib.load(MODEL_PATH)
        le = joblib.load(ENCODER_PATH)
        _logger.info("Career model loaded. Careers: %s", le.classes_)
except Exception as e:
    _logger.error("Could not train or load career model: %s", e)
    model = None
    le = None

def predict_role(answers):
    if not answers or len(answers) != 5:
        _logger.warning("predict_role: invalid answers: %s", answers)
        return "Unknown"
    if model is None or le is None:
        _logger.error("predict_role: model or label encoder not loaded")
        return "Unknown"
    try:
        answers = [int(a) for a in answers]
        question_cols = [
            'math_score',
            'science_score',
            'computer_score',
            'problem_solving_score',
            'creativity_score'
        ]
        X_input = pd.DataFrame([answers], columns=question_cols)
        role_encoded = model.predict(X_input)[0]
        role = le.inverse_transform([role_encoded])[0]
        return role
    except Exception as e:
        _logger.error("predict_role error: %s", e)
        return "Unknown"


def predict_role_with_confidence(answers):
    """Return (career, confidence) where confidence is 0..1.

    Falls back to ("Unknown", 0.0) on invalid input or model errors.
    """
    if not answers or len(answers) != 5 or model is None or le is None:
        return "Unknown", 0.0

    try:
        answers = [int(a) for a in answers]
        question_cols = [
            'math_score',
            'science_score',
            'computer_score',
            'problem_solving_score',
            'creativity_score'
        ]
        X_input = pd.DataFrame([answers], columns=question_cols)
        role_encoded = model.predict(X_input)[0]
        role = le.inverse_transform([role_encoded])[0]

        confidence = 0.0
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(X_input)[0]
            confidence = float(max(proba)) if len(proba) else 0.0

        return role, max(0.0, min(1.0, confidence))
    except Exception as e:
        _logger.error("predict_role_with_confidence error: %s", e)
        return "Unknown", 0.0
