# CareerWave ML Fairness, Privacy & Limitations

**Updated:** 2026-12-29

---

## 1. Privacy & Fairness Safeguards
- **No Demographic Predictors:** `gender_x`, `region`, `school_type`, `family_income_level`, and `preferred_language` are strictly banned by `PROHIBITED_DEMOGRAPHIC_COLUMNS` in `ml/feature_schema.py` and rejected by `dataset_validation.py`.
- **No PII in Splits or Features:** Future real-world student datasets may pass a hashed `group_id` to `leakage_resistant_split()` solely to prevent the same student's surveys from appearing in both train and test splits; `group_id` is never passed to the preprocessor or model.
- **4-Domain Parity:** `STEM`, `CREATIVE`, `FINANCE`, and `MEDICAL` are all represented in `CANONICAL_TAXONOMY`, and `evaluate_classifier()` reports per-category metrics.

## 2. Known Limitations
- **Synthetic Data Ceiling:** Synthetic rule-approximation datasets test pipeline correctness and baseline separability, not real-world student outcomes.
- **Real-World Validation Required:** Production ML promotion remains blocked until consented, de-identified student outcome data is collected and evaluated.
