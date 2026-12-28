# CareerWave Data Quality Report

**Generated from:** `scripts/audit_datasets.py` (run 2026-12-28 on `data/recovered/CAREERWAVEE/data/`)

---

## 1. Quality Summary

| Metric | `cwi_dataset_30000.xlsx` | `recommendation_dataset_10000.csv` | `recommendation_dataset_10000_backup.csv` |
|---|---|---|---|
| Rows × Columns | 30,000 × 15 | 20,000 × 8 | 10,000 × 8 |
| Missing / Null Values | 0 | 0 | 0 |
| Exact Duplicate Rows | 0 (0.00%) | **18,934 (94.67%)** | 44 (0.44%) |
| Feature Duplicates w/ Label Conflict | 0 | 42 | 116 |
| Invalid `q1–q5` Range (`<1` or `>5`) | 0 | 0 | 0 |
| Categories Present | `STEM` (10,121), `Creative` (9,972), `Finance` (9,907) | `Finance` (6,668), `STEM` (6,668), `Creative` (6,664) | `Finance` (3,455), `STEM` (3,325), `Creative` (3,220) |
| Target Classes | 12 (`2,427–2,591` each) | 12 (`1,666–1,667` each) | 12 (`770–876` each) |
| Sensitive / Demographic Columns | None | None | None |

---

## 2. Primary vs. Backup Recommendation Dataset Comparison

- **Not identical:** `recommendation_dataset_10000.csv` (20,000 × 8) vs `recommendation_dataset_10000_backup.csv` (10,000 × 8).
- **Columns:** Identical 8-column schema (`category`, `q1`, `q2`, `q3`, `q4`, `q5`, `score`, `recommended_career`).
- **Overlap:** Only 12 exact rows overlap (coincidental collisions on the discrete `{1..5}^5` grid).
- **Documented Explanation:** `regenerate_rec_dataset.py` backed up the original 10,000-row random dataset to `recommendation_dataset_10000_backup.csv` and overwrote `recommendation_dataset_10000.csv` with 20,000 clustered synthetic rows.

---

## 3. Target Leakage, Evaluation Risks & Fairness

1. **Severe Duplicate Leakage (`recommendation_dataset_10000.csv`):** 18,934 of 20,000 rows (94.67%) are exact duplicates. A random 80/20 `train_test_split` places near-identical copies in both train and test sets, artificially inflating test accuracy.
2. **Direct Target Leakage in `score` (`recommendation_dataset_10000.csv`):** `regenerate_rec_dataset.py` computes `score = clip(5.0 - mean(|target_career_profile - answers|), 1.0, 5.0)`. At training time, `score` (`4.0–5.0`) leaks distance to the *assigned label's* centroid, whereas at inference time `survey_engine.py` passes the student's weighted average (`1.0–5.0`).
3. **Formulaic CWI Target (`cwi_dataset_30000.xlsx`):** `cwi` is a deterministic weighted sum of 5 numeric features; XGBoost learning this formula only proves function approximation of synthetic weights, not real-world career readiness validity.
4. **Missing `MEDICAL` Category:** None of the 3 datasets include `MEDICAL`, leaving medical recommendations strictly rule-based.
5. **Fairness & Student Privacy (42-feature `career_model.pkl`):** While the 3 recovered datasets have no demographic columns, `career_model.pkl` (trained on absent `master_dataset_filled.csv`) relies on `gender_x`, `region`, `school_type`, and `family_income_level`. Using socioeconomic or demographic attributes in career suitability scoring risks unfairly steering under-resourced students away from high-growth careers; contextual support must remain separate from career aptitude.
