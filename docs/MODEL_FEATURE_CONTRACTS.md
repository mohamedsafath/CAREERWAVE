# CareerWave Model Feature Contracts

**Verified via:** `scripts/audit_models.py` (SHA-256 verified before `joblib.load`)  
**Runtime:** Python 3.13.5, scikit-learn 1.8.0, XGBoost 3.2.0

---

## 1. Artifact Contracts Summary

### 1.1 `models/xgb_cwi/v1/xgb_cwi_pipeline.pkl`
- **SHA-256:** `b467ff5d334c451245dc2a91d6ef2fa399979439e5487ab6feca4a62f2cc701b`
- **Object Type:** `sklearn.pipeline.Pipeline` (`pre` -> `xgb`)
- **Estimator:** `XGBRegressor(objective='reg:squarederror', n_estimators=600, max_depth=3, learning_rate=0.05)`
- **Input Features (11):**
  1. `category` (`str`, `OneHotEncoder`: `['Creative', 'Finance', 'STEM']`)
  2–6. `q1`, `q2`, `q3`, `q4`, `q5` (`float`/`int`, `StandardScaler`)
  7–11. `interest_match`, `skill_match`, `academic_score`, `personality_alignment`, `demand_score` (`float`, `StandardScaler`)
- **Output:** Continuous scalar CWI score (`float`). `predict_proba` not supported.

### 1.2 `services/xgb_recommendation_10000_model.pkl`
- **SHA-256:** `7c280c25ff405177e186e81e63e826f0fca240fb40a73590f5410068437719ac`
- **Object Type:** `dict` (`model`, `label_encoder`, `category_encoder`)
- **Estimator:** `XGBClassifier(objective='multi:softprob', n_estimators=500, max_depth=8, learning_rate=0.1)`
- **Input Features (7):** `['cat_enc', 'q1', 'q2', 'q3', 'q4', 'q5', 'score']` (`int`/`float`)
- **Category Encoder (3 classes):** `['Creative', 'Finance', 'STEM']` (no `Medical`)
- **Target Classes (12):** `AI Engineer`, `Accountant`, `Animator`, `CA/CFA`, `Data Scientist`, `Fashion Designer`, `Financial Analyst`, `Graphic Designer`, `Investment Banker`, `Robotics Engineer`, `Software Engineer`, `UX Designer`.
- **Output:** Integer class index (decoded via `label_encoder`) + `predict_proba` vector.

### 1.3 `services/xgb_overall_grade_careers_model.pkl`
- **SHA-256:** `42cb53cdd435517a2ef0835ea4112b6d5fe654ecddde1a375f9b57c6a7fa1d0f`
- **Object Type:** `dict` (`model`, `label_encoder`)
- **Estimator:** `XGBClassifier(objective='multi:softprob')`
- **Input Features (1):** `['overall_grade']` (`float`)
- **Target Classes (40):** 40 career labels (`AI Engineer` through `UI/UX Designer`).
- **Status:** Unused in production endpoints; 1-feature grade-only prediction is insufficient for career guidance.

### 1.4 `services/career_encoder.pkl` & `services/career_cat_encoder.pkl`
- **`career_encoder.pkl` (`f83b99c1...`):** `LabelEncoder` with 23 career classes matching `career_model.pkl["label_encoder"]`.
- **`career_cat_encoder.pkl` (`2beac14b...`):** `LabelEncoder` with 4 classes: `['CREATIVE', 'FINANCE', 'MEDICAL', 'STEM']`.

### 1.5 `models/career_model/v1/career_model.pkl` (42-Feature Bundle)
- **SHA-256:** `659d208a84822b8eb9f8a02c2cc1e5a9fd3add093278f0450223149e76ba85c6`
- **Object Type:** `dict` (`pipeline`, `label_encoder`, `feature_numeric` [37], `feature_categorical` [5])
- **Pipeline:** `ColumnTransformer(num=Pipeline(SimpleImputer(median), StandardScaler), cat=Pipeline(SimpleImputer(constant), OneHotEncoder))` -> `XGBClassifier` (23 classes)
- **Target Classes (23):** `Accountant`, `Admin`, `Artist`, `Business`, `Chef`, `Civil Servant`, `Data Scientist`, `Designer`, `Doctor`, `Engineer`, `Farmer`, `Graphic Designer`, `IT Professional`, `Journalist`, `Lawyer`, `Media`, `Nurse`, `Pharmacist`, `Pilot`, `Psychologist`, `Social Worker`, `Sports Coach`, `Teacher`.

---

## 2. Complete 42-Feature Mapping Table (`career_model.pkl`)

| # | Feature Name | Type | Survey Field | Available Source | Required Transformation | Missing Info / Notes | Integration Feasibility |
|---|---|---|---|---|---|---|---|
| 1 | `math_score` | Numeric | None | Profile (`marks10`/`marks12` overall only) | Subject-level score (0–100) | No per-subject marks in survey or profile | Missing |
| 2 | `science_score` | Numeric | None | Profile (overall only) | Subject-level score (0–100) | No per-subject marks | Missing |
| 3 | `english_score` | Numeric | None | Profile (overall only) | Subject-level score (0–100) | No per-subject marks | Missing |
| 4 | `social_score` | Numeric | None | None | Subject-level score (0–100) | Not collected anywhere | Missing |
| 5 | `computer_score` | Numeric | None | None | Subject-level score (0–100) | Not collected anywhere | Missing |
| 6 | `overall_grade` | Numeric | None | Profile (`marks10`, `marks12`) | Average/normalize to training scale | Scale/bounds require training script check | Derivable (with profile) |
| 7 | `logical_reasoning_score` | Numeric | Indirect (STEM Q1/Q5) | `answers` / `fit_score` | Scale 1–5 to training range | Not directly measured | Derivable (approx.) |
| 8 | `numerical_ability_score` | Numeric | Indirect (Finance Q1) | `answers` | Scale 1–5 to training range | Not directly measured | Derivable (approx.) |
| 9 | `verbal_reasoning_score` | Numeric | None | None | Standardized score | Not measured in survey | Missing |
| 10 | `memory_power_score` | Numeric | None | None | Standardized score | Not measured in survey | Missing |
| 11 | `creativity_score` | Numeric | Indirect (Creative Q1–Q2) | `answers` / `fit_score` | Scale 1–5 to training range | Category-dependent | Derivable (approx.) |
| 12 | `problem_solving_score` | Numeric | Indirect (STEM Q1/Q5) | `answers` | Scale 1–5 to training range | Category-dependent | Derivable (approx.) |
| 13 | `interest_scientific` | Numeric | Indirect (STEM survey) | `category` + `answers` | RIASEC-style 0–1 / 1–5 score | Only asked if STEM selected | Missing / Partial |
| 14 | `interest_artistic` | Numeric | Indirect (Creative survey) | `category` + `answers` | RIASEC-style score | Only asked if Creative selected | Missing / Partial |
| 15 | `interest_social` | Numeric | Indirect (Medical/team Qs) | `answers` | RIASEC-style score | Not directly measured | Missing |
| 16 | `interest_enterprising` | Numeric | Indirect (Finance Q7–Q8) | `answers` | RIASEC-style score | Only asked if Finance selected | Missing / Partial |
| 17 | `interest_realistic` | Numeric | None | None | RIASEC-style score | Not collected | Missing |
| 18 | `interest_conventional` | Numeric | None | None | RIASEC-style score | Not collected | Missing |
| 19 | `quiz_accuracy` | Numeric | None | None (survey is Likert 1–5) | Accuracy % | Survey has no right/wrong answers | Impossible to reconstruct |
| 20 | `attendance_rate` | Numeric | None | None | Attendance % | School telemetry absent | Impossible to reconstruct |
| 21 | `avg_session_duration` | Numeric | None | None | Minutes | Telemetry not persisted | Impossible to reconstruct |
| 22 | `tasks_completed` | Numeric | None | None | Count | Telemetry not persisted | Impossible to reconstruct |
| 23 | `games_played` | Numeric | None | None | Count | No games feature in app | Impossible to reconstruct |
| 24 | `parent_support_level` | Numeric | None | None | Ordinal/numeric | Not collected | Impossible to reconstruct |
| 25 | `teacher_feedback_score` | Numeric | None | None | Numeric | Not collected | Impossible to reconstruct |
| 26 | `grammar_score` | Numeric | None | None | Numeric | Not collected | Impossible to reconstruct |
| 27 | `spelling_accuracy` | Numeric | None | None | Numeric | Not collected | Impossible to reconstruct |
| 28 | `reading_speed_wpm` | Numeric | None | None | WPM | Not collected | Impossible to reconstruct |
| 29 | `stem_avg` | Numeric | None | Derived `(math+science+computer)/3` | Mean of #1, #2, #5 | Depends on missing subject marks | Missing |
| 30 | `humanities_avg` | Numeric | None | Derived `(english+social)/2` | Mean of #3, #4 | Depends on missing subject marks | Missing |
| 31 | `science_ratio` | Numeric | None | Derived from #2, #6 | Ratio | Depends on missing subject marks | Missing |
| 32 | `math_ratio` | Numeric | None | Derived from #1, #6 | Ratio | Depends on missing subject marks | Missing |
| 33 | `creative_problem` | Numeric | None | Derived from #11, #12 | Composite | Depends on #11, #12 | Derivable (approx.) |
| 34 | `reasoning_avg` | Numeric | None | Derived from #7, #8, #9 | Mean | Depends on #9 (`verbal_reasoning`) | Missing |
| 35 | `academic_engagement` | Numeric | None | Derived from #19–#22 | Composite | Depends on missing telemetry | Impossible to reconstruct |
| 36 | `stem_minus_humanities` | Numeric | None | Derived `#29 - #30` | Difference | Depends on missing subject marks | Missing |
| 37 | `lang_score_avg` | Numeric | None | Derived from #3, #26, #27 | Mean | Depends on missing language tests | Impossible to reconstruct |
| 38 | `gender_x` | Categorical | None | None | `Female/Male/Other/female/male` | Demographic; fairness risk | Avoid collecting |
| 39 | `region` | Categorical | None | None | `Rural/Semi-urban/Urban` | Demographic; fairness risk | Avoid collecting |
| 40 | `school_type` | Categorical | None | None | `government/private` | Demographic; fairness risk | Avoid collecting |
| 41 | `family_income_level` | Categorical | None | None | Mixed income + parental degree strings | Corrupted/demographic; fairness risk | Avoid collecting |
| 42 | `preferred_language` | Categorical | None | None | 8 Indian/English languages | Not collected in survey | Missing |

### Summary of 42-Feature Feasibility
- **Directly available from existing survey:** `0 / 42`
- **Approximately derivable (only with profile + scaling assumptions):** `5 / 42` (`overall_grade`, `logical_reasoning_score`, `numerical_ability_score`, `creativity_score`, `problem_solving_score` + `creative_problem`)
- **Missing from current app (would require new survey/profile fields):** `17 / 42`
- **Impossible to reconstruct reliably / unethical demographic inputs:** `19 / 42` (school telemetry, language tests, `gender_x`, `region`, `school_type`, `family_income_level`)

**Conclusion:** The 42-feature `career_model.pkl` should **not** be connected to the 10-question survey endpoint. It must be replaced by a clean, non-demographic, survey-aligned model in Phase 2.
