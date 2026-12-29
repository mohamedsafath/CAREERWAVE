# CareerWave Reproducible ML Training Pipeline

**Config:** `configs/training_config.json`  
**Orchestrator:** `CAREERWAVEE/CW/api/retrain_pipeline.py` & `scripts/train_models.py`

---

## 1. End-to-End Pipeline Flow

```mermaid
flowchart LR
    A["Raw Dataset (CSV)"] --> B["dataset_validation.py: Schema, Range, Leakage & Demographic Check"]
    B --> C["data_preparation.py: Deduplicate & Remove Conflicting Labels"]
    C --> D["splitting.py: StratifiedGroupKFold (Zero Feature-Group Overlap)"]
    D --> E["Train Split"]
    D --> F["Validation Split"]
    D --> G["Held-Out Test Split"]
    E --> H["training.py: Fit Preprocessor + Candidates (Dummy, LR, RF, XGB)"]
    H --> I["evaluation.py: Metrics + Calibration + Per-Category Breakdown"]
    F --> I
    G --> I
    I --> J["artifacts/experimental/ (.pkl + .metadata.json + SHA-256)"]
    I --> K["registry.py: Register as evaluated_synthetic / evaluated_real_world (active=false)"]
    K -->|"Requires evaluated_real_world + explicit_approval=True"| L["Production Promotion Gate"]
```

---

## 2. Reproducible Commands

```zsh
# 1. Generate a deterministic synthetic rule-approximation dataset (gitignored)
python scripts/generate_training_data.py --samples 240 --seed 42 --output data/generated/synthetic_survey_smoke.csv

# 2. Validate dataset schema, ranges, and leakage/demographic rules
python scripts/validate_training_data.py data/generated/synthetic_survey_smoke.csv

# 3. Train & evaluate candidate models (does NOT promote to production)
python scripts/train_models.py --dataset data/generated/synthetic_survey_smoke.csv --seed 42 --version exp-v1 --no-register
```
