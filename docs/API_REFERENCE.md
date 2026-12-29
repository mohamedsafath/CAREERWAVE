# CareerWave Backend API Reference

Complete runtime specification is defined in `docs/openapi.yaml` and `docs/API_ENDPOINT_INVENTORY.md`.

## Summary of Core Endpoint Groups
- **Authentication & Privacy (`/api/auth/*`):** Cookie-first `HttpOnly` `session_token` + `csrf_token` (`X-CSRF-Token` required on state-changing requests), `X-API-Client: 1` optional Bearer token delivery, self-service `DELETE /api/auth/delete-account` with cascading cleanup, and admin-only management routes.
- **Password Recovery (`/api/auth/forgot-password`, `/api/auth/reset-password`):** High-entropy single-use tokens, disabled (`503`) by default until live SMTP delivery is configured.
- **Surveys, Recommendations & CWI (`/survey/<category>`, `/recommend`, `/api/cwi`):** Deterministic rule-based career guidance and CWI scoring across `STEM`, `CREATIVE`, `FINANCE`, and `MEDICAL`; experimental ML disabled by default.
- **AI & Counselor (`/api/scout`, `/chat`, `/resume/enhance`, `/counselor/*`):** `@require_auth`, `1..4000` char limits (`1..20000` for resume content), bounded LLM timeouts, and deterministic offline fallback.
- **PDF Reports (`/download/pdf*`) & Behavioral Tracking (`/fit-score/track-behavior`, `/fit-score/behavioral-insights/<student_id>`):** `@require_auth` + server-side `owner_id` / `student_id` ownership enforcement (`403` on cross-user access).
