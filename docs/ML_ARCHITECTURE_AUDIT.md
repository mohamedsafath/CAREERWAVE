# CareerWave ML Architecture Audit

**Date:** 2026-12-28  
**Branch:** `careerwave/production-readiness`  
**Runtime Audited:** Python 3.13.5, scikit-learn 1.8.0, XGBoost 3.2.0 (CPU)

---

## 1. Survey-to-Recommendation & CWI Execution Flow

```mermaid
flowchart TD
    A["Frontend: user_survey.html / script.js"] -->|"POST /recommend (category, 10-14 answers)"| B["app.py: recommend()"]
    B -->|"Validate token & inputs"| C["unified_decision_engine.py: get_recommendation_bundle()"]
    C --> D["survey_engine.py: calculate_score(category, answers)"]
    D -->|"Attempts rf_fit_score.load_random_forest()"| E{"rf_cwi_pipeline.pkl exists?"}
    E -->|"No (Missing)"| F["Fallback: Category-weighted 10-Q score (1.0 - 5.0)"]
    E -->|"Yes (Inactive)"| G["0.7 * RF + 0.3 * weighted_score"]
    F --> H["recommender.py: generate_recommendations(category, score_data)"]
    F --> I["ml_recommender.py: predict_role_with_confidence(answers[:5], category, score)"]
    I --> J{"Category in STEM/Creative/Finance & 5 valid answers?"}
    J -->|"Yes"| K["xgb_recommendation_10000_model.pkl (7 features -> 12 classes)"]
    J -->|"No (e.g. MEDICAL)"| L["Returns ('Unknown', 0.0)"]
    K --> M{"In _CATEGORY_WHITELIST?"}
    M -->|"No (e.g. Robotics Engineer, UX Designer, CA/CFA)"| N["Guardrail caps ML confidence to 0.39 + logs guardrail_event"]
    M -->|"Yes"| O["Keep ML prediction & probability"]
    H --> P["Rule-based career, exams, colleges, skills, internships"]
    N --> Q["Arbitration: CONTEXT / HYBRID / ML / RULE / DEGRADED"]
    O --> Q
    L --> Q
    P --> Q
    Q --> R["JSON response: recommendation + recommendations"]

    S["Frontend: cwi.html"] -->|"POST /api/cwi"| T["app.py: cwi_score()"]
    T -->|"Hardcodes q1..q5=5, maps career -> category"| U["xgb_cwi_pipeline.pkl (11 features)"]
    U --> V["CWI score (0-100) + fit label"]
```

---

## 2. Backend ML Component Audit

| Component | Purpose | Inputs | Outputs | Status & Identified Problems |
|---|---|---|---|---|
| `CAREERWAVEE/CW/api/services/ml_recommender.py` | Category-aware survey inference | `answers[:5]`, `category`, `score` | `(role, confidence)` | **Functional and integrated** for STEM, Creative, Finance. Medical/invalid inputs fall back to `("Unknown", 0.0)`. `career_model.pkl` (42-feature) is intentionally bypassed. |
| `CAREERWAVEE/CW/api/services/unified_decision_engine.py` | Deterministic arbitration between ML, rules, and context | `category`, `answers` (10), `top_career`, `fit_score`, `cwi_score` | Unified recommendation dict + alternatives | **Functional and integrated**, but `_CATEGORY_WHITELIST` omits 4 of the 12 classes predicted by `xgb_recommendation_10000_model.pkl` (`CA/CFA`, `Robotics Engineer`, `Software Engineer`, `UX Designer`), causing valid ML predictions to be capped at `0.39` confidence. |
| `CAREERWAVEE/CW/api/services/survey_engine.py` | Computes weighted survey score (1–5) & strength trait | `category`, `answers` (10) | `{score, strength, answers}` | **Functional and integrated** via weighted fallback. Attempts `load_random_forest()`, which raises `FileNotFoundError` because `rf_cwi_pipeline.pkl` is missing. |
| `CAREERWAVEE/CW/api/services/recommender.py` | Deterministic India-specific career, exam, college & profile links | `category`, `score_data` | Dict of careers, exams, colleges, skills | **Functional and integrated** for rule mappings. Top-level `load_xgb_models()` still loads `xgb_overall_grade_careers_model.pkl` into unused module globals (`grade_model`, `grade_le`). |
| `CAREERWAVEE/CW/api/services/career_fit_score.py` | 7-dimension fit scoring & SHAP-like explanation | Student profile & dimension scores | Fit report dict | **Functional and integrated** for rule-based 7-dimension scoring. `use_random_forest=True` path is unusable because `rf_cwi_pipeline.pkl` is missing and flattens arbitrary numeric dict values. |
| `CAREERWAVEE/CW/api/services/rf_fit_score.py` | Build/load Random Forest CWI pipeline | `category`, `q1..q5` | `Pipeline` (`OneHotEncoder` + `RandomForestRegressor`) | **Missing model binary** (`models/rf_cwi/v1/rf_cwi_pipeline.pkl` is absent). |
| `CAREERWAVEE/CW/api/services/model_registry.py` & `models/model_registry.json` | Resolve active model paths | `model_key`, `fallback_path` | `Path` | **Partially integrated.** `career_model` v1 and v2 are byte-identical; `rf_cwi_pipeline` points to a missing file; accuracy/date metadata are unverified historical claims. |
| `CAREERWAVEE/CW/api/retrain_pipeline.py` | Feedback audit & v2 registration | `recommendation_feedback` SQLite table | `feedback_audit_report.md` | **Placeholder/non-training.** Does not retrain any model; copies `v1/career_model.pkl` to `v2/` and writes hardcoded `accuracy: 0.935` into `model_registry.json`. |
| `CAREERWAVEE/CW/api/services/groq_recommender.py` | Groq LLM counseling & career insights | `student_profile`, `question`, `history` | Markdown guidance text / dict | **Functional with offline fallback.** `generate_career_insights()` directly instantiates `Groq(...)` instead of `llm_client.py` (unlike `get_groq_recommendations` and `ask_career_counselor`). |
| `CAREERWAVEE/CW/api/services/career_recommendation_map.py` | Dataset-driven career enrichment | `master_dataset_filled.csv` | Dict of career metadata | **Broken/missing dataset** (`master_dataset_filled.csv` is absent; falls back to `"Generalist"`). |
| `CAREERWAVEE/CW/api/app.py` (`/api/cwi`, `/api/predict-cwi`, `/api/cwi-dashboard`, `/api/master-dashboard`, `/api/career-data`) | CWI scoring and analytics dashboards | JSON payloads / CSV & XLSX datasets | CWI score or dashboard JSON | `/api/predict-cwi` and `/api/cwi` work with `xgb_cwi_pipeline.pkl`, though `/api/cwi` hardcodes `q1..q5=5` and passes `career` as `category` (and `cwi.html` lacks an `<input name="career">`). Dashboards return `503`/`404` when datasets and snapshots are absent. |

---

## 3. Classification of All ML Artifacts & Components

| Artifact / Component | Classification | Notes |
|---|---|---|
| `services/xgb_recommendation_10000_model.pkl` | **Functional and integrated** | 7-feature XGBClassifier (12 classes, 3 categories). Needs whitelist alignment in `unified_decision_engine.py` and held-out evaluation. |
| `models/xgb_cwi/v1/xgb_cwi_pipeline.pkl` | **Functional and integrated** | 11-feature XGBRegressor (`Pipeline`). Integrated in `/api/predict-cwi` and `/api/cwi`; needs category/input alignment in `/api/cwi`. |
| `models/career_model/v1/career_model.pkl` | **Functional but unused** (also **Requires original training data**) | 42-feature XGBClassifier (23 classes). Cannot be fed by the 10-question survey and includes demographic features (`gender_x`, `region`, `school_type`, `family_income_level`). |
| `services/career_encoder.pkl` | **Functional but unused** | 23-class `LabelEncoder` matching `career_model.pkl["label_encoder"]`. |
| `services/career_cat_encoder.pkl` | **Functional but unused** | 4-class `LabelEncoder` (`CREATIVE`, `FINANCE`, `MEDICAL`, `STEM`). |
| `services/xgb_overall_grade_careers_model.pkl` | **Functional but unused** | 1-feature (`overall_grade`) XGBClassifier (40 classes). Loaded in `recommender.py`, never called. |
| `models/rf_cwi/v1/rf_cwi_pipeline.pkl` | **Missing** | Referenced by `model_registry.json` and `rf_fit_score.py`, absent from both repo and `CareerWave_Models.zip`. |
| `cwi_dataset_30000.xlsx` / `recommendation_dataset_10000.csv` | **Missing from repo working tree** | Found in `CAREERWAVE.zip` under `.git` branch `full-dataset-backup` (`9ed18f5`), not in active repo. |
| `retrain_pipeline.py` v2 accuracy (`0.935`) & registry metrics | **Insufficient evidence** | Historical metadata only; no verified held-out evaluation exists in the active repo. |

---

## 4. CareerWave Index (CWI) Audit

- **Model Used:** `models/xgb_cwi/v1/xgb_cwi_pipeline.pkl` (`Pipeline(pre=ColumnTransformer, xgb=XGBRegressor)`).
- **Expected Inputs (11):** `category` (`Creative`, `Finance`, `STEM`), `q1..q5`, `interest_match`, `skill_match`, `academic_score`, `personality_alignment`, `demand_score`.
- **Direct Endpoint (`/api/predict-cwi`):** Passes JSON payload directly as a 1-row `DataFrame` to `cwi_model.predict(df)`. Returns `503` if model is absent.
- **UI Endpoint (`/api/cwi`):** Hardcodes `q1..q5 = 5` and maps `payload.get("career", "STEM")` into `"category"`. Because `OneHotEncoder` only saw `['Creative', 'Finance', 'STEM']`, passing a career name like `"Engineer"` relies on `handle_unknown` behavior rather than a valid category. Additionally, `cwi.html` has `<label id="careerLabel">Career Name:</label>` without an `<input name="career">`, which can cause `form.career.value` to fail in browser submission.
- **Random Forest CWI:** `rf_cwi_pipeline.pkl` is missing in both the repo and `CAREERWAVE.zip` (`models/rf_cwi/v1/` is an empty directory). `survey_engine.py` gracefully falls back to the deterministic weighted 10-question average (`1.0–5.0`).

---

## 5. Original Archive (`~/Desktop/CAREERWAVE.zip`) Discoveries

Inspection of `~/Desktop/CAREERWAVE.zip` (without modifying or importing into the active repo) revealed:
- **Empty `models/rf_cwi/v1/` directory:** Confirms no serialized Random Forest CWI model was present in the backup working tree.
- **Git branch `full-dataset-backup` (`9ed18f5`) inside `CAREERWAVE/.git/`:** Contains historical datasets (`CAREERWAVEE/data/cwi_dataset_30000.xlsx`, `CAREERWAVEE/data/recommendation_dataset_10000.csv`, `CAREERWAVEE/data/recommendation_dataset_10000_backup.csv`) and 19 training/inspection scripts under `CAREERWAVEE/scripts/training/` (including `train_career_model.py`, `train_xgb_cwi.py`, `train_rf_fit_score.py`, `train_xgb_recommendation_10000.py`, `train_xgb_overall_grade_careers.py`, `regenerate_dataset.py`, etc.).
- **Legacy evaluation reports:** `CONFERENCE_AUDIT_REPORT.md`, `TEST_REPORT.md`, `FINAL_TEST_REPORT.md`/`.json` exist as historical artifacts and should not be treated as current validation evidence.
