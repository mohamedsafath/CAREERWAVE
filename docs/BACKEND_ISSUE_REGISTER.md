# CareerWave Backend Issue Register

**Audit Date:** 2026-12-29 | **Branch:** `careerwave/production-readiness`

| ID | Priority | Affected Files / Routes | Observed Behavior | Expected Behavior | Remediation | Phase 3 Task |
|---|---|---|---|---|---|---|
| `BE-01` | **P0** | `routers/auth.py` (`/forgot-password`, `/reset-password`) | Returns `503` (disabled) | Secure email-based recovery with hashed single-use tokens | Implement `PASSWORD_RECOVERY_DESIGN.md` with mockable email adapter | Task 3.3 |
| `BE-02` | **P1** | `app.py` (`/resume/enhance`, `/recommend/dynamic`, `/counselor/ask`, `/chat`), `routers/counselor.py` (`/profile-analysis`, `/ask-question`) | Unauthenticated callers can trigger LLM calls (`200 OK`) | Require valid session token + per-user rate limit | Add auth guard + rate limiting on all AI endpoints | Task 3.2 |
| `BE-03` | **P1** | `routers/fit_score.py` (`/track-behavior`, `/behavioral-insights/<student_id>`), `app.py` (`/download/pdf*`) | Unauthenticated access & cross-user `student_id` / `task_id` access (IDOR) | Require auth & bind `student_id`/`task_id` to authenticated `user['id']` | Enforce ownership checks + bound `task_manager` store | Task 3.2 |
| `BE-04` | **P1** | `app.py` (`SECRET_KEY`, headers), `routers/auth.py` (`token` in JSON) | `SECRET_KEY` unset; no security headers (`nosniff`, `X-Frame-Options`); no CSRF protection | Configure `SECRET_KEY`, security headers, and CSRF/SameSite protections | Add `SECRET_KEY` check + `@app.after_request` security headers | Task 3.2 |
| `BE-05` | **P2** | `app.py` (`/api/scout`), `routers/counselor.py`, `routers/fit_score.py` | `/api/scout` error returns HTTP `200` with `{e}`; unguarded `get_json()` raises `500` | Consistent JSON `400`/`415`/`500` error schema without stack/exception leaks | **Resolved (Task 3.4):** Added `services/validation.py`, global JSON error handlers, and `/api/scout` `400`/`500` handling | Task 3.4 (Done) |
| `BE-06` | **P2** | `database.py`, `services/task_manager.py` | Connections lack `try/finally` + `timeout`; `_task_store` unbounded; missing DB indexes | Safe connection context manager, DB indexes, bounded TTL task store | **Resolved (Task 3.4):** Added `db_connection()`, `busy_timeout`, 5 indexes, `run_db_integrity_check()`, and `cleanup_expired_records()` | Task 3.4 (Done) |
| `BE-07` | **P3** | `pdf_report.py` | 13 `fpdf2` deprecation warnings (`Arial`, `txt=`, `ln=True`, `dest='S'`) + Latin-1 risk | Zero deprecation warnings, modern `fpdf2` APIs, safe Unicode handling | Modernize `generate_pdf_report_bytes()` | Task 3.6 |
