# CareerWave Backend Architecture Audit

**Date:** 2026-12-29  
**Branch:** `careerwave/production-readiness`  
**Audit Tool:** `scripts/audit_backend.py` (58 registered Flask routes, 3 blueprints, 8 SQLite tables)

---

## 1. Backend Architecture Diagram

```mermaid
flowchart TD
    Client["Web Frontend (HTML/JS)"] -->|"HTTP / JSON / Cookies / Bearer"| Flask["app.py (Flask + CORS)"]
    Flask --> AuthBP["routers/auth.py (/api/auth/*)"]
    Flask --> CounselorBP["routers/counselor.py (/counselor/*)"]
    Flask --> FitBP["routers/fit_score.py (/fit-score/*)"]
    Flask --> Core["Core Routes (/recommend, /api/cwi, /api/scout, /download/pdf, /api/*-dashboard)"]
    AuthBP --> DB["database.py (SQLite WAL)"]
    CounselorBP --> DB
    CounselorBP --> Groq["services/groq_recommender.py -> llm_client.py"]
    Core --> UDE["services/unified_decision_engine.py"]
    UDE --> Survey["services/survey_engine.py"]
    UDE --> Rules["services/recommender.py"]
    UDE --> ML["services/ml_recommender.py -> ml/*"]
    Core --> PDF["pdf_report.py + services/task_manager.py"]
    Core --> Fixtures["fixtures/*_demo.json"]
```

---

## 2. Module Inventory & Feature Status

| Component / Feature | Source Module | Status | Key Findings |
|---|---|---|---|
| User Auth & Admin RBAC | `routers/auth.py`, `database.py` | **Functional** | `bcrypt` hashing, 7-day `secrets.token_hex(32)` tokens, IP sliding-window rate limits, 5-failure account lockout. |
| Password Recovery | `routers/auth.py`, `forgot_password.html` | **Disabled Intentionally (`503`)** | Fail-closed until verified email delivery + hashed single-use token flow is implemented. |
| Survey & Rule Recommendations | `app.py`, `unified_decision_engine.py`, `recommender.py` | **Fully Functional** | Authenticated `/recommend`, 4 canonical categories, deterministic rule engine authoritative. |
| CWI Scoring & Dashboards | `app.py`, `fixtures/*` | **Fully Functional** | Deterministic CWI + labeled `SYNTHETIC_DEMO_AGGREGATE` dashboard fixtures. |
| Scout AI & Counselor Chat | `app.py`, `routers/counselor.py`, `llm_client.py` | **Partially Implemented** | `/api/scout` & `/counselor/chat` are authenticated, but `/resume/enhance`, `/recommend/dynamic`, `/counselor/ask`, `/chat`, `/counselor/profile-analysis`, `/counselor/ask-question` are unauthenticated. |
| PDF Report Generation | `app.py`, `pdf_report.py`, `task_manager.py` | **Partially Implemented** | Unauthenticated `/download/pdf*`, unbounded `_task_store`, 13 `fpdf2` deprecation warnings, Latin-1 encoding risk. |
| Fit Score Behavioral Tracking | `routers/fit_score.py`, `career_fit_score.py` | **Partially Implemented** | Unauthenticated `/fit-score/track-behavior` and `/fit-score/behavioral-insights/<student_id>` (IDOR risk). |
| Parent / Teacher / Language Features | — | **Missing / Obsolete** | No backend parent/teacher portals; `career_recommendation_map.py` references absent `master_dataset_filled.csv`. |
