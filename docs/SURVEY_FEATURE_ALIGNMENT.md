# Survey Feature Alignment Analysis

- **Inference-Time Availability:** `data_surveys.py` defines 14 questions per category (`STEM`, `CREATIVE`, `FINANCE`, `MEDICAL`), and `/recommend` accepts `10 <= len(answers) <= 14`.
- **Why `q11..q14` Matter:** In `data_preparation.py` (`_SYNTHETIC_ARCHETYPES`), `q11..q14` encode domain-specific role differentiators (e.g., AI/ML vs Biotech in STEM, UI/UX vs Acting in Creative, Equity vs Tax in Finance, Surgery vs Physiotherapy in Medical). Imputing `q11..q14` to `3.0` on 10-Q inputs drops `survey-v1` Logistic Regression accuracy from `93.40%` to `77.13%`.
- **10-Q-Only Controlled Comparison (Same `split_manifest_survey-v1.json` Splits):** A dedicated 10-Q-only `LogisticRegression` trained exclusively on `q1..q10` achieved `0.8507` validation accuracy and `0.8651` held-out test accuracy (`0.8647` macro F1) — `+9.38` percentage points higher than imputing `q11..q14` on 10-Q inputs.
- **Adapter Contract:** `ml/feature_adapter.py` validates `category` and `10..14` finite Likert answers in `[1, 5]`, preserves exact `FEATURE_COLUMNS` order, and rejects demographic/PII fields.
