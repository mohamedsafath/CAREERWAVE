# CareerWave CWI Scoring Contract

**Updated:** 2026-12-28

---

## 1. Endpoint Contracts

### `POST /api/cwi`
- **Separates `career` and `category`:** Accepts `career` (normalized via `normalize_career_name`) and `category` (`STEM`, `CREATIVE`/`ARTS`, `FINANCE`, `MEDICAL`). If `category` is omitted, infers it from `career` via `infer_category_for_career`. Invalid explicit categories return HTTP `400`.
- **Validated Numeric Inputs (all required, finite, `[0, 100]`):** `interest`, `skill`, `academics`, `personality`, `demand`. Missing, non-numeric, `NaN`/`Inf`, or out-of-range values return HTTP `400`.
- **Survey Answers:** Accepts optional `survey_answers` (5 values in `[1, 5]`) or `q1..q5`; defaults to neutral `3.0` instead of hardcoded `5`.
- **Default Deterministic Formula (`scoring_method: "deterministic"`):**
  $$\text{CWI} = \text{clamp}_{[0,100]}(0.30 \cdot \text{interest} + 0.30 \cdot \text{skill} + 0.20 \cdot \text{academics} + 0.12 \cdot \text{personality} + 0.08 \cdot \text{demand})$$
- **Limitation:** CWI is an indicative weighted alignment score, not a validated psychometric assessment.
- **Backward Compatibility:** Returns HTTP `503` if `cwi_model is None` (preserving release-readiness health contract), and `/api/predict-cwi` remains active for direct 11-feature pipeline verification.

**Example Request:**
```json
{
  "career": "Data Scientist",
  "category": "STEM",
  "interest": 80,
  "skill": 70,
  "academics": 90,
  "personality": 75,
  "demand": 85
}
```
**Example Response (`200 OK`):**
```json
{
  "career": "Data Scientist",
  "category": "STEM",
  "cwi": 79.8,
  "label": "Strong Fit",
  "scoring_method": "deterministic",
  "disclaimer": "Indicative alignment score; not a validated psychometric assessment."
}
```
