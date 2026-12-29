# CareerWave Experimental Model Selection Decision

**Date:** 2026-12-29

## 1. Candidate Comparison

| Candidate | Inputs | Held-Out Accuracy (Leakage-Free) | Macro F1 | Artifact Size | Status |
|---|---|---|---|---|---|
| Historical `xgb_recommendation_10000_model.pkl` | 7 (`cat_enc`, `q1..q5`, leaky `score`) | Unvalidated (94.67% dup + leaky `score`, no `MEDICAL`) | N/A | 7,528 KB | `legacy_unvalidated` |
| 14-Q `LogisticRegression` (`survey-v1`) | 15 (`category`, `q1..q14`) | `0.9340` (`n=2,847`); `0.7713` on 10-Q imputed | `0.9339` | 9.28 KB | `evaluated_synthetic` (`active: false`) |
| 10-Q `LogisticRegression` (temporary eval) | 11 (`category`, `q1..q10`) | `0.8612` (`n=2,456`, zero 10-Q overlap) | `0.8579` | Not persisted | Temporary comparative benchmark only |

## 2. Decision & Leakage Correction
- **10-Q Projection Leakage Finding:** Projecting `synthetic_survey_v1.csv` to `q1..q10` under the 14-Q `split_manifest_survey-v1.json` caused `420` train/val, `431` train/test, and `111` val/test 10-Q group overlaps (`2,037` exact 10-Q duplicates, `350` conflicts). Re-splitting on 10-Q hashes (`17,195` unique rows) yielded `0.8588` val / `0.8612` held-out test accuracy (`0.8579` macro F1).
- **Appropriate Experimental Models:**
  - For **14-question web surveys** (`data_surveys.py` provides 14 questions per category): `survey-v1` `LogisticRegression` (`9.28 KB`, `0.761 ms` latency, coefficient explainability).
  - For **10-question-only payloads**: a dedicated 10-Q `LogisticRegression` trained on 10-Q-deduplicated splits outperforms imputing `q11..q14` (`0.8612` vs `0.7713`).
- **Production Default:** Authoritative rule-based guidance and deterministic CWI remain active in production until consented, de-identified real-world student data is collected and evaluated.
