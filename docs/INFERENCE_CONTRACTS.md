# CareerWave Inference Contracts

**Updated:** 2026-12-28  
**Canonical Contract Module:** `CAREERWAVEE/CW/api/services/career_contracts.py`

---

## 1. Canonical Categories & Aliases

- **Canonical Categories:** `STEM`, `CREATIVE`, `FINANCE`, `MEDICAL`
- **Category Aliases:** `ARTS` -> `CREATIVE` (case-insensitive, whitespace-trimmed). Unsupported values are rejected with HTTP `400` at API boundaries (`try_normalize_category`).
- **Previously Missing ML Classes Now Mapped:**
  - `CA/CFA` -> `FINANCE`
  - `Robotics Engineer` -> `STEM`
  - `Software Engineer` -> `STEM`
  - `UX Designer` -> `CREATIVE`

---

## 2. Updated Inference Flow

```mermaid
flowchart TD
    A["Client: POST /recommend (category, 10-14 answers)"] --> B["try_normalize_category()"]
    B -->|"Invalid"| C["HTTP 400 + Fallback Recommendation"]
    B -->|"Valid (STEM/CREATIVE/FINANCE/MEDICAL)"| D["survey_engine.calculate_score()"]
    D -->|"rf_cwi_pipeline.pkl absent"| E["Deterministic 10-Q weighted score (1.0 - 5.0)"]
    E --> F["recommender.generate_recommendations()"]
    E --> G{"CAREERWAVE_EXPERIMENTAL_ML == true AND category != MEDICAL?"}
    G -->|"False (Default)"| H["Deterministic RULE Guidance (ml_experimental=false)"]
    G -->|"True (Opt-in)"| I["xgb_recommendation_10000_model.pkl + CATEGORY_WHITELIST"]
    I --> J["Rule engine remains authoritative on conflict; ML informational only"]
    F --> K["Unified Response (recommendation + career_exams/colleges/skills)"]
    H --> K
    J --> K
```

---

## 3. Representative API Examples

### `POST /recommend`
**Request:**
```json
{
  "category": "stem",
  "answers": [4, 4, 5, 4, 4, 4, 3, 4, 4, 4]
}
```
**Response (`200 OK`, default offline/guardrail mode):**
```json
{
  "category": "STEM",
  "score": 4.08,
  "strength": "Scientific Experimentation",
  "recommendation": {
    "career": "Data Scientist",
    "decision_source": "RULE",
    "source": "RULE",
    "ml_experimental": false
  }
}
```
