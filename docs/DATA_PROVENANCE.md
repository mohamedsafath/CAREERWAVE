# CareerWave Data Provenance Investigation

**Audit Date:** 2026-12-28  
**Sources Inspected:** Recovered datasets in `data/recovered/` and historical scripts from `full-dataset-backup` (`9ed18f5`).

---

## 1. Provenance Summary

| Dataset | Provenance Classification | Confidence | Evidence |
|---|---|---|---|
| `recommendation_dataset_10000.csv` | **Synthetically generated records with rule-generated centroids & leaky `score`** | **Verified** | Exact match to `regenerate_rec_dataset.py` (`np.random.seed(42)`, `TOTAL_SAMPLES = 20000`, `NOISE_STD = 0.45`, 12 `CAREER_PROFILES`). |
| `recommendation_dataset_10000_backup.csv` | **Synthetically generated records with random uniform answers & random labels** | **Verified** | Matches `generate_and_train_xgb_recommendation.py` (`random.randint(1, 5)` for `q1..q5`, `random.choice(careers)`). Uniform stats: `q1..q5` mean `~3.00`, std `~1.41`; `score` `1.0–4.6`. |
| `cwi_dataset_30000.xlsx` | **Synthetically generated records with formula-calculated CWI targets** | **Strongly Inferred** | `id` `1..30000`; `q1..q5` uniform `1–5` (mean `~3.0`, std `~1.41`); `interest_match`/`academic_score`/`personality_alignment`/`demand_score` uniform `[40, 100]`; `skill_match` uniform `[30, 100]`; `cwi` correlates linearly with those 5 metrics (`0.60`, `0.58`, `0.40`, `0.30`, `0.21`) and `~0.00` with `q1..q5`. |
| `master_dataset_filled.csv` (absent) | **Mixed / Synthetically overwritten Kaggle-derived student data** | **Verified (via scripts)** | `regenerate_dataset.py` overwrote numeric scores in `master_dataset_filled.csv` using `PROFILES` (`np.random.seed(42)`) while preserving categorical columns (`gender_x`, `family_income_level` containing Kaggle parental education strings). |

---

## 2. Detailed Generation Mechanisms

1. **No Genuine Student Records:** None of the recovered datasets contain real collected student records, consent records, or institutional provenance.
2. **Survey Answers (`q1..q5`):**
   - In `recommendation_dataset_10000.csv`: sampled from `clip(round(N(profile_mean, 0.45)), 1, 5)`.
   - In `recommendation_dataset_10000_backup.csv` and `cwi_dataset_30000.xlsx`: sampled uniformly from `{1, 2, 3, 4, 5}`.
3. **Career Labels:** Assigned via hardcoded 12-career dictionaries (`CAREER_PROFILES`) or uniform random selection (`recommendation_dataset_10000_backup.csv`).
4. **CWI Target Values:** Computed deterministically as a weighted linear combination of `interest_match`, `skill_match`, `academic_score`, `personality_alignment`, and `demand_score`.
5. **Reproducibility Seeds:** `regenerate_rec_dataset.py` and `regenerate_dataset.py` use `np.random.seed(42)`.
6. **Licensing & Redistribution:** No dataset license, IRB approval, or user consent documentation exists in the archive. Synthetic data must **never** be presented as real-world student validation.
