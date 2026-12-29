# CareerWave Training Data Schema (`careerwave.survey.v1`)

**Schema Version:** `careerwave.survey.v1`  
**Taxonomy Version:** `careerwave.taxonomy.v1`  
**Module:** `CAREERWAVEE/CW/api/ml/feature_schema.py`

---

## 1. Feature Specification

| Feature | Description | Type | Allowed Range / Values | Source | Status | Missing Policy | Preprocessing | Inference Availability | Leakage / Fairness Risk |
|---|---|---|---|---|---|---|---|---|---|
| `category` | Canonical career domain | `str` | `STEM`, `CREATIVE`, `FINANCE`, `MEDICAL` | Survey selection | Required | Reject if null/invalid | `SimpleImputer(most_frequent)` + `OneHotEncoder(handle_unknown="ignore")` | Always available | Low (domain choice) |
| `q1`–`q10` | Core Likert survey items | `int`/`float` | `[1, 5]` | `data_surveys.py` | Required | Reject if null/out-of-range | `SimpleImputer(constant=3.0)` + `StandardScaler` | Always available (`/recommend` requires 10–14) | Low |
| `q11`–`q14` | Extended Likert survey items | `int`/`float` | `[1, 5]` | `data_surveys.py` | Optional | Impute neutral `3.0` | `SimpleImputer(constant=3.0)` + `StandardScaler` | Available on 14-Q web survey | Low |
| `recommended_career` | Target career label | `str` | Verified `CATEGORY_WHITELIST` labels | Label taxonomy | Target | Reject if null/mismatched | `LabelEncoder` | N/A (Target) | Must match `category` |

### Prohibited Columns (Rejected by `dataset_validation.py`)
- **Demographic / PII:** `gender`, `gender_x`, `sex`, `region`, `school_type`, `family_income_level`, `income`, `caste`, `religion`, `preferred_language`, `email`, `phone`, `name`, `address`, `student_id`, `user_id`.
- **Target-Derived / Leaky:** `score`, `cwi`, `cwi_label`, `target`, `label_score`, `predicted_career`.

---

## 2. Architecture Choice: Single Multi-Category Classifier

A **single multi-category classifier** (`category` + `q1..q14` -> 20 canonical career classes, 5 per domain) with post-prediction `CATEGORY_WHITELIST` enforcement is used instead of 4 separate models because:
1. Unified preprocessing, schema versioning, and `model_registry.json` tracking.
2. Shared `q1..q14` feature representation and simpler single-artifact deployment.
3. Direct per-category evaluation metrics (`per_category` in `evaluation.py`) to detect domain-level regressions.
