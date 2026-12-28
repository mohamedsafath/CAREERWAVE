# CareerWave Recovered Dataset Inventory

**Recovery Source:** `~/Desktop/CAREERWAVE.zip` (`CAREERWAVE/.git` branch `full-dataset-backup`, commit `9ed18f529ad51ac816ab7ff1e56f7a6a60cdc40a`)  
**Local Storage (Gitignored):** `data/recovered/CAREERWAVEE/data/`  
**Audit Tool:** `scripts/audit_datasets.py`

---

## 1. Dataset Manifest

| Filename | Source Path (`9ed18f5`) | SHA-256 | Size (Bytes) | Rows × Cols | Sheets | Targets | Sensitive Cols | Intended Model Usage |
|---|---|---|---|---|---|---|---|---|
| `cwi_dataset_30000.xlsx` | `CAREERWAVEE/data/cwi_dataset_30000.xlsx` | `92d2f662faf1b530608cca718a4cad103649a1d7700f127fd067673d258d44e5` | 1,846,182 | 30,000 × 15 | `Sheet1` | `cwi`, `cwi_label`, `recommended_career` | None | `xgb_cwi_pipeline.pkl` & `/api/cwi-dashboard` |
| `recommendation_dataset_10000.csv` | `CAREERWAVEE/data/recommendation_dataset_10000.csv` | `ce62bdc487058aa89eeabf606bf491730de503335247c75b06c6d62c84cf1452` | 733,379 | **20,000** × 8 | N/A | `recommended_career` | None | `xgb_recommendation_10000_model.pkl` & `rf_cwi_pipeline.pkl` |
| `recommendation_dataset_10000_backup.csv` | `CAREERWAVEE/data/recommendation_dataset_10000_backup.csv` | `277578a91781fc4b6021ba6d3f31343d0f58add60adfd3154ace53074a701531` | 366,587 | 10,000 × 8 | N/A | `recommended_career` | None | Historical pre-regeneration backup |

> [!NOTE]
> `recommendation_dataset_10000.csv` contains **20,000** rows despite its filename (`10000`).  
> `master_dataset_filled.csv` and `master_dataset_final_balanced_engineering_medical_arts_finance.csv` were **not** present on `full-dataset-backup` (`9ed18f5`).

---

## 2. Column Schemas & Data Types

### `cwi_dataset_30000.xlsx` (30,000 × 15)
- `id` (`int64`), `category` (`object`: `STEM`, `Creative`, `Finance`), `q1`–`q5` (`int64`, 1–5), `interest_match` (`int64`, 40–100), `skill_match` (`int64`, 30–100), `academic_score` (`int64`, 40–100), `personality_alignment` (`int64`, 40–100), `demand_score` (`int64`, 40–100), `cwi` (`float64`, 39.55–96.85), `cwi_label` (`object`: `Good`, `Moderate`, `Excellent`, `Low`), `recommended_career` (`object`, 12 classes).

### `recommendation_dataset_10000.csv` (20,000 × 8) & `recommendation_dataset_10000_backup.csv` (10,000 × 8)
- `category` (`object`: `STEM`, `Creative`, `Finance`), `q1`–`q5` (`int64`, 1–5), `score` (`float64`), `recommended_career` (`object`, 12 classes).
