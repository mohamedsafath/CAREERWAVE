# CareerWave Model Registry & Promotion Policy

**Registry File:** `CAREERWAVEE/CW/api/models/model_registry.json`  
**Manager:** `CAREERWAVEE/CW/api/ml/registry.py`

---

## 1. Lifecycle Statuses
- `legacy_unvalidated`: Historical artifacts recovered from backup without verified held-out evaluation.
- `experimental`: Newly trained candidate not yet evaluated.
- `evaluated_synthetic`: Evaluated on synthetic rule-approximation data only (**cannot** be promoted).
- `evaluated_real_world`: Evaluated on consented, de-identified real-world student data.
- `approved`: Explicitly promoted for production use (`promote_model(..., explicit_approval=True)`).
- `retired` / `unavailable`: Decommissioned (`career_model` v1/v2) or absent (`rf_cwi_pipeline`).

## 2. Promotion Gates
1. `register_experimental_model()` refuses to register if SHA-256 or evaluation metrics are missing, and always sets `active: false`.
2. `promote_model()` raises `PermissionError` without `explicit_approval=True` and raises `ValueError` if `evaluation_status != "evaluated_real_world"`.
