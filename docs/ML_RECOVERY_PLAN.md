# CareerWave ML Recovery & Integration Plan

**Date:** 2026-12-28  
**Branch:** `careerwave/production-readiness`

---

## 1. Model Retention, Integration & Retraining Decisions

| Artifact | Decision | Rationale |
|---|---|---|
| `services/xgb_recommendation_10000_model.pkl` | **Retain & Improve Integration (Short-Term) -> Retrain with 4-Category Support (Medium-Term)** | Currently functional for `STEM`, `Creative`, `Finance`. Must fix `_CATEGORY_WHITELIST` mismatch in `unified_decision_engine.py` (`CA/CFA`, `Robotics Engineer`, `Software Engineer`, `UX Designer` are currently capped at `0.39` confidence) and evaluate on held-out data. |
| `models/xgb_cwi/v1/xgb_cwi_pipeline.pkl` | **Retain & Fix `/api/cwi` Contract** | Functional 11-feature `XGBRegressor` pipeline. Needs proper `category` mapping (`Creative`/`Finance`/`STEM`) and survey `q1..q5` inputs instead of hardcoded `5`s and career-name strings. |
| `models/career_model/v1/career_model.pkl` (and `v2`) | **Retire / Replace** | 42-feature schema cannot be populated by the 10-question survey (`0/42` direct), `v1` and `v2` are byte-identical, and it encodes sensitive demographic attributes (`gender_x`, `region`, `school_type`, `family_income_level`). |
| `services/xgb_overall_grade_careers_model.pkl` | **Retire / Keep Inactive** | 1-feature (`overall_grade`) classifier is not suitable for multi-dimensional career guidance. |
| `services/career_encoder.pkl` & `career_cat_encoder.pkl` | **Retire with `career_model.pkl` (or reuse `career_cat_encoder` if standardized)** | Unused standalone encoders. |
| `models/rf_cwi/v1/rf_cwi_pipeline.pkl` | **Rebuild / Retrain Deterministically** | Missing from both repo and backup. Rebuild using `rf_fit_score.build_random_forest_pipeline()` on verified/labeled CWI training data. |

---

## 2. Survey, Schema, and Fallback Improvements

1. **Align `_CATEGORY_WHITELIST` and `xgb_recommendation_10000_model.pkl`:**
   - Add `CA/CFA`, `Robotics Engineer`, `Software Engineer`, and `UX Designer` to `_CATEGORY_WHITELIST` (and `CAREER_EXAMS` / `CAREER_COLLEGES` in `recommender.py`) so valid ML predictions are not erroneously penalized.
2. **Add `MEDICAL` Category Support or Explicit Rule Labeling:**
   - `xgb_recommendation_10000_model.pkl` and `xgb_cwi_pipeline.pkl` only encode `Creative`, `Finance`, and `STEM`. Either retrain with `Medical` included or surface `"decision_source": "RULE"` explicitly in UI/API responses.
3. **Fix `/api/cwi` and `cwi.html` Contract:**
   - Ensure `cwi.html` includes the career/category selector (`<input name="career">` / category) and `/api/cwi` maps career -> valid domain category (`STEM`, `Creative`, `Finance`) and uses user survey `q1..q5` when available.
4. **Clean Up Dead Dataset & Model Loads:**
   - Remove unused `grade_model` loading at import time in `recommender.py`.
   - Address `career_recommendation_map.py` referencing absent `master_dataset_filled.csv`.
   - Replace `retrain_pipeline.py`'s dummy `v1 -> v2` file copy and hardcoded `accuracy: 0.935` with real training/evaluation logic.

---

## 3. Data Provenance, Synthetic Data Risks & Evaluation Strategy

- **Data Provenance:** Historical datasets (`cwi_dataset_30000.xlsx`, `recommendation_dataset_10000.csv`, `recommendation_dataset_10000_backup.csv`) and training scripts were recovered from `full-dataset-backup` (`9ed18f5`) into `data/recovered/` and audited in `docs/DATA_PROVENANCE.md` and `docs/DATA_QUALITY_REPORT.md`. All three recovered datasets are synthetic; `recommendation_dataset_10000.csv` has 94.67% exact duplicates and target leakage in `score`, while `master_dataset_filled.csv` remains absent.
- **Synthetic Data Risks:** Models trained on synthetic rule-generated data memorize the rule generator's assumptions, inflate in-distribution accuracy, and fail to generalize to real student behavior. Always label synthetic datasets clearly as `SYNTHETIC_DEMO` and never report synthetic test scores as real-world clinical/educational accuracy.
- **Required Evaluation Metrics:** Stratified train/validation/test split (e.g., 70/15/15) with fixed random seed; report macro-F1, weighted-F1, per-class precision/recall, confusion matrix, and calibration/confidence reliability for classifiers; RMSE, MAE, and $R^2$ for CWI regression.
- **Reproducibility & Versioning:** Log dataset SHA-256, feature schema version, dependency versions (`scikit-learn`, `xgboost`), and real held-out metrics in `models/model_registry.json`.

---

## 4. Bias, Fairness & Explainability Considerations

- **Exclude Protected & Socioeconomic Attributes:** Never use `gender_x`, `region`, `school_type`, or `family_income_level` as predictive features in career recommendations; doing so risks stereotyping students by gender, geography, or income.
- **Class Imbalance & Mode Collapse:** Audit class distributions across `STEM`, `Creative`, `Finance`, and `Medical` to prevent one domain or role (e.g., `Media`) from dominating predictions.
- **Explainability:** Keep `unified_decision_engine.py`'s transparent `decision_source` (`ML`, `RULE`, `HYBRID`, `CONTEXT`, `DEGRADED`) and `career_fit_score.py`'s dimension-level breakdown visible to students, with clear disclaimers that recommendations are exploratory guidance.

---

## 5. Recommended Phase 2 Task Breakdown

1. **Phase 2, Task 2 — Inspect Historical Training Scripts & Datasets in Backup Git History:**
   Examine `CAREERWAVEE/scripts/training/` and dataset schemas from `full-dataset-backup` (`9ed18f5`) in an isolated temp directory to verify data provenance, feature definitions, and whether the datasets are synthetic or Kaggle-derived.
2. **Phase 2, Task 3 — Fix Inference & Guardrail Contracts:**
   Align `_CATEGORY_WHITELIST` with `xgb_recommendation_10000_model.pkl` classes, fix `/api/cwi` category mapping and `cwi.html` form input, and remove unused/broken import-time loads.
3. **Phase 2, Task 4 — Build Deterministic Training & Evaluation Pipeline:**
   Create a reproducible, non-demographic training & evaluation pipeline for the survey classifier (including `Medical`), XGBoost CWI, and Random Forest CWI (`rf_cwi_pipeline.pkl`), recording verified held-out metrics and SHA-256 hashes in `model_registry.json`.
4. **Phase 2, Task 5 — Restore Dashboard Analytics with Verified Data:**
   Restore `/api/cwi-dashboard` and `/api/master-dashboard` using verified, clearly labeled data and add regression tests for all ML endpoints and dashboards.
