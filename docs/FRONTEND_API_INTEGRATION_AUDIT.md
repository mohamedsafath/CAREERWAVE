# Frontend-Backend API Integration Audit

Cross-referenced `scripts/audit_frontend.py` output against Flask's `59` runtime routes (`audit_backend.py`) and `docs/openapi.yaml`.

## Confirmed Integration Defects
1. **`FE-01` (P0):** `index.html:492` calls `POST /api/send-notification`, which does not exist in Flask (`404 Not Found`).
2. **`FE-02` (P0):** `fit_score.html:1750` calls `POST /api/cwi` without `credentials: 'include'` and `X-CSRF-Token`, causing `403 CSRF token missing or invalid` for authenticated cookie users.
3. **`FE-03` (P2):** `career_mindmap.html`, `counselor.html`, and `fit_score.html` have inline error handlers that do not uniformly extract standardized Task 3.4 `{error: {message}}` payloads.

## Verified Compliant Integrations
- `login.html`, `signup.html`, `forgot_password.html`, `profile.html`, `admin.html`, `resume.html`, `cwi.html`, and `script.js` all use `credentials: 'include'`, `X-CSRF-Token` on mutations, and zero `localStorage` `authToken`/`Bearer` headers.
- Surveys on `recommend.html` / `script.js` collect `10` questions (`q1..q10`) across `STEM`, `CREATIVE`, `FINANCE`, `MEDICAL`, matching the Phase 2 ML feature adapter.
