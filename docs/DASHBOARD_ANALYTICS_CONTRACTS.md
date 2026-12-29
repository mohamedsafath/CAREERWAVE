# CareerWave Analytics Dashboard Contracts

- **`GET /api/cwi-dashboard`:** Serves aggregate CWI distribution, average CWI per career, category distribution, score bands, and component averages from `cwi_dataset_30000.xlsx` if present locally, or `CAREERWAVEE/CW/api/fixtures/cwi_dashboard_demo.json`. Explicitly labeled `data_source: "SYNTHETIC_DEMO_AGGREGATE"`, `is_demo_data: true`.
- **`GET /api/master-dashboard`:** Serves 4-category distribution, 20-class career counts, dataset quality indicators, and experimental model comparison metrics from `CAREERWAVEE/CW/api/fixtures/master_dashboard_demo.json` when no raw master dataset is present. Explicitly sets `original_master_dataset_restored: false` and `is_demo_data: true`.
- **Empty / Missing State:** Returns HTTP `503` (`/api/cwi-dashboard`) or `404` (`/api/master-dashboard`) if datasets, fixtures, and DB snapshots are all unavailable.
