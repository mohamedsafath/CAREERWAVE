# Phase 3 Implementation Plan (Backend Completion)

**Baseline:** Phase 3, Task 1 Audit (`BACKEND_ISSUE_REGISTER.md`)

## Mandatory Release Tasks
1. **Task 3.2 — Authentication, Session, Authorization & Security Headers (`BE-02`, `BE-03`, `BE-04`):**
   - Require authentication on `/resume/enhance`, `/recommend/dynamic`, `/counselor/ask`, `/chat`, `/counselor/profile-analysis`, `/counselor/ask-question`, `/download/pdf*`, and `/fit-score/track-behavior` + `/fit-score/behavioral-insights/<student_id>`.
   - Enforce `user_id` ownership on async PDF/mindmap tasks and behavioral insights.
   - Configure `SECRET_KEY`, `@app.after_request` security headers, and `Cache-Control: no-store` on `/api/auth/*`.
2. **Task 3.3 — Secure Email-Based Password Recovery (`BE-01`):**
   - Implement hashed, expiring, single-use reset tokens in `otp_codes`, generic responses, throttling, session revocation, and mockable email delivery.
3. **Task 3.4 — Input Validation, Consistent Error Handling & DB Integrity (`BE-05`, `BE-06`):**
   - Fix `/api/scout` `200`-on-error leak, add `get_json(silent=True)` + global JSON error handlers, add DB connection context manager + indexes, and bound `task_manager._task_store`.
4. **Task 3.5 — Backend Regression & Security Test Suite:**
   - Add tests for every newly protected endpoint, IDOR prevention, password recovery flow, error contracts, and task-store bounds.

## Optional / Quality Tasks
5. **Task 3.6 — PDF Modernization & AI Fallback Polish (`BE-07`):**
   - Modernize `pdf_report.py` (`fpdf2` `helvetica`, `text=`, `new_x`/`new_y`, `bytes(pdf.output())`) to eliminate all 13 deprecation warnings and handle Unicode safely.
