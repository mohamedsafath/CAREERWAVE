# CareerWave ML End-to-End Test Report

**Environment:** Python 3.13.5, macOS ARM64 (`arm64`), scikit-learn 1.8.0, XGBoost 3.2.0  
**Execution Conditions:** `GROQ_API_KEY=''`, `OPENAI_API_KEY=''`, isolated temporary SQLite databases.

| Verification Area | Test Suite / Command | Outcome | Notes |
|---|---|---|---|
| Offline Regression & ML Suite | 15 `pytest` modules (`tests/test_phase2_e2e.py` through `tests/test_cascading_delete.py`) | **74 passed, 13 warnings** | 13 `fpdf2` `DeprecationWarning`s in `pdf_report.py` deferred to Phase 3. |
| Clean-Checkout Deployment (No `.pkl` / No Raw Data) | Isolated git worktree `/tmp/cw_clean_check` | **69 passed, 2 skipped, 13 warnings** | 2 skipped tests in `test_recovered_models.py` require private `.pkl` binaries by design. |
| Experimental Operating Modes (10 scenarios) | `test_phase2_e2e.py::test_ten_experimental_operating_modes` | **Passed** | Disabled, valid, missing, corrupt, bad SHA-256, bad schema, category mismatch, retired status, invalid input, rule conflict. |
| Deterministic CWI & Dashboards | `test_phase2_e2e.py`, `test_inference_contracts.py`, `test_dashboards_and_evaluation.py` | **Passed** | All 4 categories, `[0, 100]` bounds, `NaN`/negative rejection, missing `cwi_model`, labeled demo fixtures. |
| Model & Dataset Integrity | `scripts/audit_models.py` & `scripts/audit_datasets.py` | **Passed** | All 6 historical model and 3 recovered dataset SHA-256 checksums unchanged. |
| Build & Entrypoint | `pip check`, `compileall`, `gunicorn --check-config` | **Passed** | Exit code `0`. |
