# CareerWave Synthetic Benchmark Dataset (`synthetic_survey_v1.csv`)

- **Schema:** `careerwave.survey.v1` | **Taxonomy:** `careerwave.taxonomy.v1`
- **Provenance:** `SYNTHETIC_RULE_APPROXIMATION` (seed `42`, noise `std=0.75`)
- **SHA-256:** `29bbe7dc6afb30f0a8e54f2db64d5b42f88dc46897f1d59a7772d3a43c094500`
- **Raw Rows:** `20,000` × `17` columns (`5,000` per category; `1,000` per career across 20 classes)
- **Duplicates & Conflicts Removed:** `65` exact duplicates + `10` conflicting-group rows (`5` pairs) -> **`19,925` unique prepared rows**
- **Splits (`StratifiedGroupKFold`, zero group overlap):** Train `14,231` | Val `2,847` | Held-Out Test `2,847`
- **Reproducible Command:**
  `python scripts/generate_training_data.py --samples 20000 --seed 42 --output data/generated/synthetic_survey_v1.csv`
