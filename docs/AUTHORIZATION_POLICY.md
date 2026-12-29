# CareerWave Authorization Policy

Centralized in `CAREERWAVEE/CW/api/services/security.py` (`get_authenticated_user`, `require_auth`, `require_admin`).

## Route Classification
1. **Public:** Static pages (`/` , `/*.html`, `/script.js`, `/style.css`), `/api/health`, `/api/career-mindmap*`, `/api/career-mindmap-list`, `/survey/<category>`, `/recommend` (stateless rule-based exploration), `/api/cwi` (stateless deterministic CWI), `/api/auth/signup`, `/api/auth/login`, `/api/auth/csrf-token`.
2. **Authenticated (`@require_auth` -> HTTP 401 when unauthenticated):**
   - Auth/profile: `/api/auth/me`, `/api/auth/profile` (`GET`/`PUT`), `/api/auth/delete-account`
   - AI & Counselor: `/api/scout`, `/chat`, `/resume/enhance`, `/recommend/dynamic`, `/counselor/ask`, `/counselor/profile-analysis`, `/counselor/ask-question`
   - PDF tasks: `/download/pdf`, `/download/pdf/status/<task_id>`, `/download/pdf/result/<task_id>`
   - Behavioral tracking: `/fit-score/track-behavior`, `/fit-score/behavioral-insights/<student_id>`
3. **Owner-Only (HTTP 403 on cross-user access):**
   - `/download/pdf/status/<task_id>` and `/download/pdf/result/<task_id>` verify `task["owner_id"] == user["id"]` (unless `is_admin`).
   - `/fit-score/track-behavior` and `/fit-score/behavioral-insights/<student_id>` verify `student_id == str(user["id"])` (unless `is_admin`).
4. **Administrative (`@require_admin` -> HTTP 403 for non-admins):**
   - `/api/auth/admin-check`, `/api/auth/admin/stats`, `/api/auth/admin/users`, `/api/auth/admin/promote`, `/api/auth/admin/demote`, `/api/auth/admin/delete-user`.
5. **Intentionally Disabled:**
   - `/api/auth/forgot-password`, `/api/auth/reset-password` (`503` until Phase 3, Task 3).
