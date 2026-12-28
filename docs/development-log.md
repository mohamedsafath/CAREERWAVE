# CareerWave Development Log

Chronological record of verified engineering milestones, environment checks, and test results on branch `careerwave/production-readiness`.

---

## 2026-12-28 — Phase 1, Task 1: Inspection & Synchronization Plan
- **Findings:**
  - `/Users/apple/Desktop/CareerWave` was empty prior to cloning.
  - Remote `origin/main` was at `fc4a85f148a284122a958b35e9f059dfe9f6b612`; `origin/careerwave/production-readiness` was at `83e039e58e0b9fcd971d931d4114fd7c6d6bff5c`.
  - `~/Desktop/CAREERWAVE.zip` (744 MB) contained nested `.venv/` and `Lib/site-packages/`, `.env` files, `careerwave.db`, 10 `.pkl` files, and untracked scripts, but **no `.csv` or `.xlsx` training datasets** outside `Lib/site-packages/`.
  - `~/Desktop/CareerWave_Models.zip` (20 MB) contained 10 `.pkl` artifacts matching `scripts/restore_models.py`.
  - `~/Downloads/CareerWave_Phase1_and_Model_Recovery.patch` (51 KB) modified 23 files cleanly against `main`.

## 2026-12-28 — Phase 1, Task 2: Repository Synchronization & Patch Application
- Cloned `https://github.com/mohamedsafath/CAREERWAVE.git` into `/Users/apple/Desktop/CareerWave` and checked out `careerwave/production-readiness` (`83e039e`).
- Validated and applied `~/Downloads/CareerWave_Phase1_and_Model_Recovery.patch` (`23 files changed, 567 insertions(+), 267 deletions(-)`).
- **Issue Resolved:** `.gitignore` line 13 (`Scripts/`) matched `scripts/restore_models.py` on macOS's case-insensitive filesystem; staged it explicitly with `git add -f scripts/restore_models.py`.
- Verified no `.env`, `.db`, `.sqlite`, `.pkl`, `.venv`, or API keys were staged.
- **Commit:** `2bc4b0af5b6530d5696c2bcb0c8ff01eda499f1b` pushed to `origin/careerwave/production-readiness`. `main` remained untouched at `fc4a85f148a284122a958b35e9f059dfe9f6b612`.

## 2026-12-28 — Phase 1, Task 3: Environment Setup, Model Restoration & Offline Verification
- **Python Environment:** Created `.venv` with local `Python 3.13.5` (macOS Apple Silicon; `python3.12` not installed locally, CI targets `3.12.16`).
- **Dependencies:** Installed `requirements.txt` (`flask==3.1.3`, `scikit-learn==1.8.0`, `xgboost==3.2.0`, `gunicorn==27.0.1`, etc.) and `pytest==9.2.0`; `python -m pip check` passed (`No broken requirements found.`).
- **Model Restoration:** Ran `python scripts/restore_models.py ~/Desktop/CareerWave_Models.zip` and restored 6 SHA-256-verified `.pkl` files:
  - `models/xgb_cwi/v1/xgb_cwi_pipeline.pkl`
  - `models/career_model/v1/career_model.pkl`
  - `services/career_encoder.pkl`
  - `services/career_cat_encoder.pkl`
  - `services/xgb_recommendation_10000_model.pkl`
  - `services/xgb_overall_grade_careers_model.pkl`
- **Build & Entrypoint Checks:**
  - `python -m compileall -q CAREERWAVEE/CW/api` exited `0`.
  - `python -m gunicorn --check-config --chdir CAREERWAVEE/CW/api app:app` exited `0`.
- **Offline Regression Suite (`pytest`):**
  - Ran 9 test modules under `CAREERWAVEE/tests/` with `GROQ_API_KEY=''`, `OPENAI_API_KEY=''`, and `CAREERWAVE_DB_PATH=/tmp/careerwave-ci-test.db`.
  - **Result:** `31 passed, 13 warnings in 42.54s` (all 13 warnings are `DeprecationWarning`s from `fpdf2` in `CAREERWAVEE/CW/api/pdf_report.py` for `Arial`, `txt`, `ln`, and `dest='S'`).
