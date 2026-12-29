# CareerWave Recommendation Explainability

- **Rule Explanations:** Generated deterministically from domain interest score, fit alignment, and readiness indicators (`unified_decision_engine._build_reasoning`).
- **Experimental Logistic Regression Explanations (`ml/explainability.py`):**
  - Maps transformed `StandardScaler` + `LogisticRegression.coef_` contributions back to `q1..q14` question labels (`_QUESTION_LABELS`) for the predicted class.
  - Reports top positive contributing survey items without claiming causal relationships or using heavyweight external libraries.
- **Uncertainty & Abstention (`compute_uncertainty_status`):**
  - Flags `abstained` when top class probability `< 0.25` (5× uniform 20-class baseline `0.05`) and `ambiguous` when top-2 margin `< 0.10`.
  - Labels probabilities explicitly as experimental synthetic-trained class probabilities, never probability of career success.
