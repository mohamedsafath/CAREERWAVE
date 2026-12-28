import logging
import os
from services.career_contracts import normalize_category as _canonical_category

_logger = logging.getLogger(__name__)
_RF_MISSING_LOGGED = False


def calculate_score(category: str, answers: list):
    global _RF_MISSING_LOGGED
    _logger.debug("User answers: %s", answers)
    # Fallback for empty or invalid answers
    if not answers or not isinstance(answers, list) or not all(isinstance(x, (int, float)) for x in answers):
        answers = [3] * 10

    def normalize_category(value: str) -> str:
        return _canonical_category(value, allow_fallback=True, default="STEM")

    def get_category_weights(cat_key: str):
        # 10 weights (one per survey question), sum = 1.0
        weights = {
            "STEM":     [0.12, 0.13, 0.15, 0.12, 0.10, 0.12, 0.08, 0.07, 0.06, 0.05],
            "CREATIVE": [0.14, 0.12, 0.10, 0.08, 0.10, 0.12, 0.10, 0.08, 0.08, 0.08],
            "FINANCE":  [0.15, 0.15, 0.12, 0.12, 0.10, 0.10, 0.08, 0.07, 0.06, 0.05],
            "MEDICAL":  [0.12, 0.13, 0.12, 0.12, 0.10, 0.10, 0.09, 0.08, 0.07, 0.07],
        }
        return weights.get(cat_key, weights["STEM"])

    cat_key = normalize_category(category)
    # Use all 10 answers
    ten_answers = [float(x) for x in answers[:10]]
    if len(ten_answers) < 10:
        ten_answers += [3.0] * (10 - len(ten_answers))

    category_weights = get_category_weights(cat_key)
    weighted_score = sum(w * s for w, s in zip(category_weights, ten_answers))

    # Also keep the first 5 for optional RF scoring when the artifact exists
    five_answers = ten_answers[:5]

    score = weighted_score
    try:
        from .rf_fit_score import MODEL_PATH as _RF_MODEL_PATH, load_random_forest
        if os.path.exists(_RF_MODEL_PATH):
            import pandas as pd
            rf = load_random_forest()
            input_frame = pd.DataFrame([{
                "category": cat_key,
                "q1": five_answers[0],
                "q2": five_answers[1],
                "q3": five_answers[2],
                "q4": five_answers[3],
                "q5": five_answers[4],
            }])
            model_score = float(rf.predict(input_frame)[0])
            score = (0.7 * model_score) + (0.3 * weighted_score)
        elif not _RF_MISSING_LOGGED:
            _logger.info("[RF Score] Optional RF pipeline absent at %s; using deterministic weighted score.", _RF_MODEL_PATH)
            _RF_MISSING_LOGGED = True
    except Exception as e:
        _logger.warning("[RF Score] Fallback to deterministic weighted score: %s", e)
        score = weighted_score

    score = max(1.0, min(5.0, score))
    # Dynamic trait labels for 10 questions
    trait_labels = {        "STEM": [
            "Logical Problem Solving",
            "Tech Curiosity",
            "Scientific Experimentation",
            "Tech Adaptability",
            "Complex Problem Breakdown",
            "Coding Skills",
            "Robotics Interest",
            "Science Project Participation",
            "Advanced Math Comfort",
            "Technical Teamwork"
        ],
        "CREATIVE": [
            "Visual/Musical Expression",
            "Originality",
            "Artistic Design",
            "Creative Tools",
            "Presentation Confidence",
            "Writing/Content Creation",
            "Photography/Videography",
            "Creative Collaboration",
            "Public Performance",
            "Art Form Exploration"
        ],
        "FINANCE": [
            "Numerical Work",
            "Chart Analysis",
            "Market Interest",
            "Investment Planning",
            "Data-Driven Decisions",
            "Financial News Interest",
            "Entrepreneurship",
            "Business Competition",
            "Risk Analysis",
            "Business Teamwork"
        ],
        "MEDICAL": [
            "Human Body Knowledge",
            "Biology Interest",
            "Patient Care",
            "Chemistry & Medicines",
            "Community Health Service",
            "Disease & Treatment Knowledge",
            "Clinical Comfort",
            "Patient Empathy",
            "Medical Research Interest",
            "Health Teamwork"
        ]
    }
    labels = trait_labels.get(cat_key, ["General Aptitude"] * len(ten_answers))
    # Dynamic strength logic for 10 answers
    if ten_answers == [5]*10:
        strength = f"Exceptional {category} Talent"
    elif ten_answers == [1]*10:
        strength = "Needs Foundational Guidance"
    elif ten_answers.count(5) >= 6:
        strength = f"High {labels[ten_answers.index(max(ten_answers))]}"
    elif ten_answers.count(1) >= 6:
        strength = f"Low {labels[ten_answers.index(min(ten_answers))]}"
    else:
        max_idx = ten_answers.index(max(ten_answers)) if ten_answers else 0
        strength = labels[max_idx]
    return {
        "score": score if score == score else 3.0,  # NaN check
        "strength": strength if strength else "General Aptitude",
        "answers": [float(x) for x in answers]  # pass ALL answers (Q11+ used by recommender clusters)
    }
