# CareerWave Model Evaluation Protocol

**Module:** `CAREERWAVEE/CW/api/ml/evaluation.py`

---

## 1. Classification Metrics
Every evaluation report records:
- Overall: `accuracy`, `macro_precision`, `macro_recall`, `macro_f1`, `weighted_precision`, `weighted_recall`, `weighted_f1`
- Baseline comparison: `DummyClassifier(strategy="most_frequent")` accuracy & `accuracy_lift_over_baseline`
- Calibration: `log_loss`, `mean_confidence`, `empirical_accuracy`, `confidence_accuracy_gap`
- Granular: `per_category` (`STEM`, `CREATIVE`, `FINANCE`, `MEDICAL`), `per_class` (`precision`, `recall`, `f1_score`, `support`), and `confusion_matrix`

## 2. Regression Metrics (Experimental CWI Comparison)
- `mae`, `rmse`, `r2`, `mean_baseline_rmse`, and `prediction_range` (`min`, `max`, `all_finite`).
- Authoritative CWI remains the deterministic formula (`0.30*interest + 0.30*skill + 0.20*academics + 0.12*personality + 0.08*demand`).

## 3. Provenance & Interpretation Rules
- Every report embeds `dataset_provenance`, `dataset_sha256`, `eval_rows`, `feature_schema_version`, `seed`, `hyperparameters`, `dependency_versions`, `evaluated_at`, and `limitations`.
- Synthetic benchmark results are tagged `evaluation_status: "evaluated_synthetic"` and must never be reported as real-world predictive accuracy.
