# CareerWave Model-to-Dataset Compatibility Matrix & Readiness Decisions

**Date:** 2026-12-28

---

## 1. Compatibility Matrix

| Model Artifact | Required Features | Matching Recovered Dataset | Available Columns | Missing Columns | Target Compatibility | Training Script | Reproducibility & Readiness |
|---|---|---|---|---|---|---|---|
| `xgb_recommendation_10000_model.pkl` (7 features) | `cat_enc`, `q1..q5`, `score` | `recommendation_dataset_10000.csv` (20k) | `category`, `q1..q5`, `score` (`cat_enc` via `LabelEncoder`) | None (`MEDICAL` absent) | `recommended_career` (12 classes) | `regenerate_rec_dataset.py` | **Reproducible, but leaky** (`score` leaks target centroid; 94.67% duplicates) |
| `xgb_cwi_pipeline.pkl` (11 features) | `category`, `q1..q5`, `interest_match`, `skill_match`, `academic_score`, `personality_alignment`, `demand_score` | `cwi_dataset_30000.xlsx` (30k) | All 11 columns present | None (`Medical` absent) | `cwi` (continuous) | `train_xgb_cwi.py` | **Reproducible** on synthetic formula data; `cwi.html`/`/api/cwi` contract needs alignment |
| `career_model.pkl` (42 features) | 37 numeric + 5 demographic/cat | None (`master_dataset_filled.csv` absent) | 0 / 42 in recovered datasets | All 42 | `career_label` (23 classes) | `train_career_model_v2.py` | **Not reproducible; retire** (missing dataset + demographic bias) |
| `xgb_overall_grade_careers_model.pkl` (1 feature) | `overall_grade` | None (`master_dataset_final_balanced...csv` absent) | 0 / 1 | `overall_grade`, `Careers` | 40 classes | `train_xgb_overall_grade_careers.py` | **Not reproducible; retire** |
| Missing `rf_cwi_pipeline.pkl` (6 features) | `category`, `q1..q5` | `recommendation_dataset_10000.csv` | `category`, `q1..q5` | None (target computed via `CATEGORY_WEIGHTS`) | Weighted score (1–5) | `train_rf_fit_score.py` | **Script available**; fits deterministic formula |
| `career_encoder.pkl` / `career_cat_encoder.pkl` | — | None (matched absent `master_dataset_filled.csv`) | — | — | 23 careers / 4 categories | `retrain_with_category.py` | Retire or repurpose `career_cat_encoder` |

---

## 2. Dataset Readiness Decisions

| Dataset | Readiness Classification | Recommended Action |
|---|---|---|
| `cwi_dataset_30000.xlsx` | **Insufficient for real-world validation** (also **Suitable only for development smoke testing** / **dashboard demo**) | Retain locally for reproducible CWI pipeline & `/api/cwi-dashboard` smoke/demo testing, explicitly labeled as synthetic formula data. Do not claim real-world predictive accuracy. |
| `recommendation_dataset_10000.csv` | **Not suitable for training** (in current form) | Do not retrain on it as-is due to 94.67% exact duplicates and target leakage in `score`. If used for experimental pipeline testing, deduplicate, drop leaky `score`, add `MEDICAL`, or regenerate clean de-duplicated synthetic data + prioritize transparent rule-based + consented real data collection. |
| `recommendation_dataset_10000_backup.csv` | **Not suitable for training** | Retain as historical reference only; uniform random inputs with random career labels carry no predictive signal. |
