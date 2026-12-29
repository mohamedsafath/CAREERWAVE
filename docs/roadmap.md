# CareerWave Production-Readiness Roadmap

- **Owner:** Mohamed Safath
- **Development Branch:** `careerwave/production-readiness`
- **Production Branch:** `main` (protected; never merge without owner approval)
- **Baseline:** `fc4a85f148a284122a958b35e9f059dfe9f6b612` (`main`)

---

## Phase 1: Project Setup and Verification — COMPLETE (Pending Final Sign-Off)
- [x] **Task 1:** Inspect local workspace, `~/Desktop/CAREERWAVE.zip`, `~/Desktop/CareerWave_Models.zip`, `~/Downloads/CareerWave_Phase1_and_Model_Recovery.patch`, and remote GitHub refs.
- [x] **Task 2:** Clone repository, check out `careerwave/production-readiness`, validate & apply Phase 1 patch, commit (`2bc4b0a`), and push to GitHub while keeping `main` untouched.
- [x] **Task 3:** Create isolated `.venv`, install pinned dependencies (`requirements.txt` + `pytest==9.2.0`), restore 6 checksum-verified `.pkl` models via `scripts/restore_models.py`, run `compileall`, Gunicorn `--check-config`, and all 31 offline regression tests, and initialize `docs/roadmap.md` and `docs/development-log.md`.

## Phase 2: Machine Learning and Dataset Recovery — IN PROGRESS
- [x] **Task 1:** Audit ML architecture, inspect all 6 checksum-verified artifacts via `scripts/audit_models.py`, map the 42-feature `career_model.pkl` contract, search `CAREERWAVE.zip` (located datasets & training scripts on `full-dataset-backup` `9ed18f5`), and publish `docs/ML_ARCHITECTURE_AUDIT.md`, `docs/MODEL_FEATURE_CONTRACTS.md`, and `docs/ML_RECOVERY_PLAN.md`.
- [x] **Task 2:** Recover historical datasets and training scripts from `full-dataset-backup` (`9ed18f5`) into gitignored `data/recovered/`, create `scripts/audit_datasets.py` + tests, and publish `docs/DATASET_INVENTORY.md`, `docs/DATA_PROVENANCE.md`, `docs/DATA_QUALITY_REPORT.md`, `docs/HISTORICAL_TRAINING_AUDIT.md`, and `docs/MODEL_DATASET_COMPATIBILITY.md`.
- [x] **Task 3:** Fix inference & guardrail contracts (`services/career_contracts.py`, `CAREERWAVE_EXPERIMENTAL_ML` opt-in guardrail, `/api/cwi` & `cwi.html` career/category separation + deterministic CWI scoring, dead `grade_model` load removal, `groq_recommender` `llm_client` routing) and publish `docs/INFERENCE_CONTRACTS.md`, `docs/ML_GUARDRAILS.md`, and `docs/CWI_SCORING_CONTRACT.md`.
- [x] **Task 4:** Build reproducible ML training & evaluation infrastructure (`CAREERWAVEE/CW/api/ml/`, `configs/training_config.json`, `scripts/generate_training_data.py`, `validate_training_data.py`, `train_models.py`, `evaluate_models.py`), replace `retrain_pipeline.py`, upgrade `model_registry.json`, fix deterministic `/api/cwi` availability without optional models, add `test_ml_pipeline.py`, and update CI.
- [x] **Task 5:** Enforce held-out split-manifest isolation in `evaluate_models.py`, benchmark all 4 classifier candidates on `synthetic_survey_v1.csv` (`logistic_regression` top experimental candidate at `0.9340` held-out accuracy; production promotion blocked), restore `/api/cwi-dashboard` and `/api/master-dashboard` with labeled aggregate demo fixtures, and publish `docs/MODEL_COMPARISON_REPORT.md`, `docs/SYNTHETIC_BENCHMARK.md`, `docs/MODEL_ROBUSTNESS_REPORT.md`, and `docs/DASHBOARD_ANALYTICS_CONTRACTS.md`.
- [x] **Task 6:** Integrate experimental Logistic Regression safely behind `CAREERWAVE_EXPERIMENTAL_ML=false` with SHA-256 verification (`ml_recommender.py`), `feature_adapter.py`, `explainability.py` (coefficient contributions + abstention/ambiguity), frontend exploratory card (`script.js`), 10-Q comparison (`0.8651` held-out accuracy), GitHub Actions pre-job investigation, and comprehensive tests (`test_experimental_integration.py`).
- [x] **Task 7:** Complete Phase 2 E2E verification (`test_phase2_e2e.py`), clean-checkout worktree verification (`69 passed, 2 skipped`), leakage-free 10-Q re-evaluation (`0.8612` accuracy), and publish `docs/PHASE2_COMPLETION_REPORT.md`, `docs/ML_END_TO_END_TEST_REPORT.md`, `docs/ML_RELEASE_READINESS_CHECKLIST.md`, `docs/MODEL_SELECTION_DECISION.md`, and `docs/CI_BLOCKERS.md`.

## Phase 3: Backend Completion — NEXT
### Mandatory Release Requirements
- [x] **Task 1:** Full Flask endpoint inventory & backend audit (`scripts/audit_backend.py`, `docs/BACKEND_ARCHITECTURE_AUDIT.md`, `docs/API_ENDPOINT_INVENTORY.md`, `docs/BACKEND_SECURITY_AUDIT.md`, `docs/DATABASE_SCHEMA_AND_INTEGRITY.md`, `docs/PASSWORD_RECOVERY_DESIGN.md`, `docs/BACKEND_ISSUE_REGISTER.md`, `docs/PHASE3_IMPLEMENTATION_PLAN.md`).
- [x] **Task 2:** Authentication, session management, authorization/IDOR hardening on AI, PDF, and behavioral endpoints, and security headers (`docs/AUTHENTICATION_ARCHITECTURE.md`, `docs/SESSION_SECURITY.md`, `docs/AUTHORIZATION_POLICY.md`, `docs/CSRF_AND_BROWSER_SECURITY.md`, `docs/PDF_TASK_SECURITY.md`).
- [x] **Task 3:** Secure email-based password recovery (`services/email_service.py`, `services/password_recovery.py`, `password_reset_tokens` + `user_sessions` tables, `tests/test_password_recovery.py`, `docs/PASSWORD_RECOVERY_IMPLEMENTATION.md`).
- [x] **Task 4:** GitHub Actions CI recovery (`52458038105`), input validation (`services/validation.py`), standardized JSON error handling, `/api/scout` `500`-on-error fix, and SQLite connection/index/cleanup improvements (`docs/API_VALIDATION_CONTRACTS.md`, `docs/API_ERROR_HANDLING.md`, `docs/DATABASE_INTEGRITY_IMPROVEMENTS.md`, `docs/DATABASE_MIGRATION_GUIDE.md`).
- [x] **Task 5:** Backend regression test suite expansion (`test_pdf_modernization.py`, `test_scout_reliability.py`, `test_api_contracts.py`), API reference & OpenAPI spec (`docs/openapi.yaml`, `docs/API_REFERENCE.md`), and `fpdf2` modernization (`BE-07` resolved with zero deprecation warnings).
### Optional / Quality Enhancements
- [x] **Task 6 (Closure):** Final backend verification, Phase 3 completion gate, and Phase 4 implementation plan (`tests/test_phase3_closure.py`, `docs/PHASE3_COMPLETION_REPORT.md`, `docs/BACKEND_END_TO_END_TEST_REPORT.md`, `docs/BACKEND_RELEASE_READINESS_CHECKLIST.md`, `docs/PHASE4_IMPLEMENTATION_PLAN.md`).
- [ ] Audit and repair all Flask endpoints (`CAREERWAVEE/CW/api/`).
- [ ] Implement secure authentication and email-based password recovery (OTP never returned to client, expiry, one-time use, rate limits, session revocation).
- [ ] Improve session management, input validation, and authorization on student records.
- [ ] Complete Groq AI integration and Scout chatbot functionality with timeouts and explicit fallback states.
- [ ] Improve PDF reports (`fpdf2` deprecation cleanup + layout), career mind maps, and personalized recommendations.
- [ ] Protect student information and prevent API abuse.

## Phase 4: Frontend Completion
- [x] **Task 1:** Comprehensive frontend page audit, user-journey assessment, and UI/UX improvement planning (`scripts/audit_frontend.py`, `docs/FRONTEND_PAGE_INVENTORY.md`, `docs/FRONTEND_ISSUE_REGISTER.md`, `docs/FRONTEND_ACCESSIBILITY_AUDIT.md`, `docs/FRONTEND_RESPONSIVE_AUDIT.md`).
- [x] **Task 2:** Design consistency, shared UI components, and duplicate stylesheet cleanup (`theme-common.css?v=20261229ds1`, `script.js`, `tests/test_design_system.py`, `docs/FRONTEND_DESIGN_SYSTEM.md`, `FE-05` resolved).
- [x] **Task 3:** Responsive layouts (`390x844` mobile overflow fixes) and WCAG 2.2 AA accessibility improvements (`FE-03`, `FE-04`, `FE-07` resolved; `tests/test_frontend_accessibility.py`, `tests/test_responsive_contracts.py`).
- [x] **Task 4:** Auth, survey, recommendation, and CWI (`fit_score.html` CSRF, `index.html` notification) integration fixes (`FE-01`, `FE-02` resolved; `cwApiRequest`, `cwExtractErrorMessage`, `tests/test_frontend_api_integration.py`, `tests/test_frontend_auth_contracts.py`).
- [x] **Task 5:** Interactive tool UX, CDN offline resilience, loading, empty, and error states (`FE-06` resolved; `profile-avatar.svg`, `dashboard.html` -> `data_dashboard.html`, `defer` CDNs + table/print fallbacks, Scout lock/timeout/empty-state, `tests/test_dashboard_consolidation.py`, `tests/test_frontend_cdn_resilience.py`, `tests/test_interactive_tool_contracts.py`).
- [x] **Task 6:** Browser end-to-end verification and Phase 4 closure (`tests/e2e/`, `requirements-dev.txt`, CI `browser-e2e` job, `FE-08`/`FE-09` resolved, `docs/PHASE4_COMPLETION_REPORT.md`, `docs/PHASE5_IMPLEMENTATION_PLAN.md`).

## Phase 5: Database and Infrastructure
- [ ] Evaluate SQLite vs PostgreSQL for production; implement durable storage and migrations.
- [ ] Improve background tasks, caching, and concurrency.
- [ ] Configure structured logging and readiness/liveness health checks.
- [ ] Implement database backup/restore procedures and Docker/Docker Compose setup.

## Phase 6: Testing and Security
- [ ] Implement comprehensive unit, integration, and end-to-end tests.
- [ ] Perform dependency vulnerability checks.
- [ ] Audit authentication, authorization, SQL injection, XSS, and CSRF protections.
- [ ] Perform controlled load testing (`locustfile.py`) and fix issues.

## Phase 7: CI/CD and Deployment
- [ ] Verify GitHub Actions CI (`ubuntu-latest`) on `careerwave/production-readiness`.
- [ ] Deploy to a free-tier staging environment first, configure env vars securely, and verify persistence.
- [ ] Complete production deployment only after staging verification and owner approval.

## Phase 8: Portfolio Readiness
- [ ] Update `README.md`, architecture diagrams, API/install/deployment docs, and verified model metrics.
- [ ] Add screenshots, live staging/demo URL, and resume/portfolio/LinkedIn summary.
