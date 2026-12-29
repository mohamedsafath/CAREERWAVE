"""Confidence, uncertainty abstention, and coefficient-based explainability helpers."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ml.feature_schema import ALL_NUMERIC_FEATURES

_QUESTION_LABELS: dict[str, dict[str, str]] = {
    "STEM": {
        "q1": "Math & logical problem solving",
        "q2": "Machines, software & systems curiosity",
        "q3": "Scientific experimentation",
        "q4": "Comfort learning new technologies",
        "q5": "Breaking down complex problems",
        "q6": "Coding & programming interest",
        "q7": "Robotics & automation interest",
        "q8": "Science projects & fairs",
        "q9": "Advanced mathematics comfort",
        "q10": "Technical team collaboration",
        "q11": "AI, ML & data science interest",
        "q12": "Large-scale systems & infrastructure",
        "q13": "Cybersecurity, networking & cloud",
        "q14": "Biology + technology (biotech)",
    },
    "CREATIVE": {
        "q1": "Visual or musical expression",
        "q2": "Original & imaginative ideas",
        "q3": "Design, painting & storytelling",
        "q4": "Creative software & tools",
        "q5": "Confidence presenting ideas",
        "q6": "Writing & content creation",
        "q7": "Photography & videography",
        "q8": "Creative team collaboration",
        "q9": "Public performance comfort",
        "q10": "Learning new art forms",
        "q11": "Acting, theatre & film performance",
        "q12": "Fashion, interior & spatial aesthetics",
        "q13": "Dance & choreography",
        "q14": "UI/UX & brand visual systems",
    },
    "FINANCE": {
        "q1": "Working with numbers & budgets",
        "q2": "Analysing charts & reports",
        "q3": "Markets, banking & economics",
        "q4": "Savings & investment planning",
        "q5": "Data-driven decision making",
        "q6": "Following financial news",
        "q7": "Entrepreneurship & startups",
        "q8": "Business competitions",
        "q9": "Risk analysis comfort",
        "q10": "Business teamwork",
        "q11": "Financial modelling & valuations",
        "q12": "Tax planning, auditing & compliance",
        "q13": "Retail banking & wealth advisory",
        "q14": "Macroeconomics & public budgets",
    },
    "MEDICAL": {
        "q1": "Human anatomy & physiology interest",
        "q2": "Biology & life sciences interest",
        "q3": "Helping sick or injured people",
        "q4": "Chemistry & medicines interest",
        "q5": "Community healthcare motivation",
        "q6": "Diseases & treatments interest",
        "q7": "Clinical & hospital comfort",
        "q8": "Patience & empathy with patients",
        "q9": "Medical research & health tech",
        "q10": "Health & lab teamwork",
        "q11": "Surgical & precision interventions",
        "q12": "Emergency & trauma care",
        "q13": "Physiotherapy & rehabilitation",
        "q14": "Mental health & psychological wellbeing",
    },
}


def compute_uncertainty_status(
    probabilities: np.ndarray,
    classes: list[str],
    *,
    abstention_threshold: float = 0.25,
    ambiguity_margin: float = 0.10,
    top_n: int = 3,
) -> dict[str, Any]:
    """Assess experimental prediction ambiguity and abstention from class probabilities."""
    probs = np.asarray(probabilities, dtype=float)
    order = np.argsort(probs)[::-1]
    top_idx = int(order[0])
    top_prob = float(probs[top_idx])
    second_prob = float(probs[int(order[1])]) if len(order) > 1 else 0.0
    margin = top_prob - second_prob

    abstained = top_prob < abstention_threshold
    ambiguous = (not abstained) and (margin < ambiguity_margin)
    status = "abstained" if abstained else ("ambiguous" if ambiguous else "confident_experimental")

    top_alternatives = [
        {"career": str(classes[int(i)]), "probability": round(float(probs[int(i)]), 4)}
        for i in order[:top_n]
    ]

    return {
        "abstained": abstained,
        "ambiguous": ambiguous,
        "uncertainty_status": status,
        "top_probability": round(top_prob, 4),
        "runner_up_probability": round(second_prob, 4),
        "margin": round(margin, 4),
        "top_alternatives": top_alternatives,
    }


def explain_logistic_regression_prediction(
    bundle: dict[str, Any],
    input_df: pd.DataFrame,
    class_idx: int,
    *,
    category: str,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Compute top coefficient-based feature contributions for a LogisticRegression pipeline."""
    pipeline = bundle["pipeline"]
    pre = pipeline.named_steps.get("preprocessor")
    clf = pipeline.named_steps.get("clf")
    if pre is None or clf is None or not hasattr(clf, "coef_"):
        return []

    transformed = pre.transform(input_df)[0]
    cat_pipe = pre.named_transformers_.get("cat")
    cat_dim = len(cat_pipe.named_steps["onehot"].categories_[0]) if cat_pipe is not None else 0
    num_transformed = transformed[cat_dim:]
    num_coefs = clf.coef_[int(class_idx)][cat_dim:]

    q_labels = _QUESTION_LABELS.get(category, {})
    items: list[dict[str, Any]] = []
    for q_col, val, coef in zip(ALL_NUMERIC_FEATURES, num_transformed, num_coefs):
        raw_val = input_df[q_col].iloc[0]
        if pd.isna(raw_val):
            continue
        items.append({
            "feature": q_col,
            "label": q_labels.get(q_col, q_col),
            "answer": float(raw_val),
            "contribution": round(float(val * coef), 4),
        })

    items.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    return [i for i in items if i["contribution"] > 0][:top_k] or items[:top_k]
