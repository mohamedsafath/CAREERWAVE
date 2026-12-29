# CareerWave Experimental Model Comparison Report

**Date:** 2026-12-29  
**Environment:** Python 3.13.5, macOS ARM64 (`arm64`), scikit-learn 1.8.0, XGBoost 3.2.0 (peak RSS: 421.0 MB)  
**Dataset:** `data/generated/synthetic_survey_v1.csv` (`SYNTHETIC_RULE_APPROXIMATION`, SHA-256: `29bbe7dc6afb30f0a8e54f2db64d5b42f88dc46897f1d59a7772d3a43c094500`)  
**Partitions (Zero Group Overlap):** Train = `14,231` | Validation = `2,847` | Held-Out Test = `2,847` (seed `42`)

---

## 1. Held-Out Test Comparison Table

| Algorithm | Accuracy | Macro F1 | Weighted F1 | Training Time | Single Inference Latency | Artifact Size |
|---|---|---|---|---|---|---|
| DummyClassifier | 0.0502 | 0.0048 | 0.0048 | 0.0079 s | 0.754 ms | 6.14 KB |
| Logistic Regression | **0.9340** | **0.9339** | **0.9339** | **0.1091 s** | **0.761 ms** | **9.28 KB** |
| Random Forest | 0.9276 | 0.9276 | 0.9276 | 0.5068 s | 2.540 ms | 48,951.97 KB |
| XGBoost | 0.9273 | 0.9272 | 0.9272 | 1.2295 s | 1.155 ms | 4,983.15 KB |

---

## 2. Realistic 10-Question Inference (Missing `q11..q14` Imputed)

| Algorithm | 10-Q Held-Out Accuracy | 10-Q Macro F1 | Lift Over Dummy |
|---|---|---|---|
| Logistic Regression | **0.7713** | **0.7476** | +0.7211 |
| XGBoost | 0.7569 | 0.7379 | +0.7067 |
| Random Forest | 0.7162 | 0.6947 | +0.6660 |

---

## 3. Recommended Experimental Candidate & Promotion Status
- **Recommended Experimental Candidate:** `logistic_regression` (`survey-v1`), achieving the highest validation (`0.9343`) and held-out test (`0.9340`) accuracy, best 10-Q robustness (`0.7713`), fastest training (`0.1091 s`), and smallest artifact size (`9.28 KB`) for free-tier cloud deployment.
- **Production Promotion Blocked:** All candidates are tagged `evaluation_status: "evaluated_synthetic"` and remain `active: false`. High benchmark accuracy reflects separability of the synthetic rule-approximation archetypes, **not** real-world student suitability.
- **Rule-Engine Agreement:** ~`28.0%–28.5%` on 200 test samples because the rule engine outputs coarse score-band defaults while the 20-class taxonomy differentiates 5 roles per domain.
- **CWI Strategy:** Deterministic CWI remains authoritative. Historical `xgb_cwi_pipeline.pkl` achieved `RMSE=0.2378`, `MAE=0.1868`, `R2=0.9993` on `cwi_dataset_30000.xlsx` (`SYNTHETIC_FORMULA_CWI_30000`), confirming it merely approximates a synthetic linear formula.
