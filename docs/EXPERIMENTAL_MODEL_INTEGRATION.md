# CareerWave Experimental Model Integration

**Updated:** 2026-12-29

## 1. Architecture Flow

```mermaid
flowchart TD
    A["POST /recommend (category, 10-14 answers)"] --> B["unified_decision_engine.py"]
    B --> C["Authoritative Rule Engine (survey_engine + recommender)"]
    B --> D{"CAREERWAVE_EXPERIMENTAL_ML == true?"}
    D -->|"False (Default)"| E["experimental_ml: {enabled: false, status: 'disabled'}"]
    D -->|"True (Opt-In)"| F["ml_recommender.load_experimental_logistic_regression()"]
    F -->|"Verify status, schema, path & SHA-256"| G{"Artifact valid?"}
    G -->|"No (missing/corrupt)"| H["Graceful fallback: available=false + Rule Guidance"]
    G -->|"Yes"| I["feature_adapter.adapt_survey_payload() -> Pipeline -> explainability.py"]
    I --> J["Attach experimental_ml + disagreement_note (Rule remains authoritative)"]
    C --> K["JSON Response + Exploratory Disclaimer"]
    E --> K
    H --> K
    J --> K
```

## 2. Key Safeguards
- Disabled by default (`CAREERWAVE_EXPERIMENTAL_ML=false`).
- Verifies registry `status`, `feature_schema_version == careerwave.survey.v1`, safe repo-relative path, and SHA-256 checksum before `joblib.load()`.
- Never overrides authoritative rule-based recommendations on conflict.
