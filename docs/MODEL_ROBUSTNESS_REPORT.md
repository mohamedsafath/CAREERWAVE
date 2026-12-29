# CareerWave Model Robustness & Fairness Report

- **Perturbation Stability (+1 on `q1` across 100 test rows):** Logistic Regression `0.97`, Random Forest `0.99`, XGBoost `0.99`.
- **10-Q Missing Optional Features (`q11..q14` imputed to `3.0`):** Logistic Regression retains `0.7713` accuracy vs `0.7569` (XGBoost) and `0.7162` (Random Forest).
- **Privacy & Fairness:** Demographic and socioeconomic fields (`gender_x`, `region`, `school_type`, `family_income_level`, `preferred_language`) are strictly rejected by `dataset_validation.py`. Excluding demographic inputs prevents direct demographic stereotyping, though empirical fairness validation requires consented real-world student data.
