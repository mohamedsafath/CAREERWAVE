# CareerWave Authentication Architecture

## 1. Overview
CareerWave uses database-backed opaque session tokens issued by `routers/auth.py` (`POST /api/auth/signup`, `POST /api/auth/login`) and stored as SHA-256 digests in SQLite (`users.session_token`).

## 2. Browser vs API Client Delivery
- **Browser clients (default):** Session tokens are delivered exclusively via an `HttpOnly`, `SameSite=Lax` cookie (`session_token`). Raw tokens are omitted from JSON responses and never stored in `localStorage`.
- **Explicit API clients (`X-API-Client: 1`):** May receive the raw `token` in the login/signup JSON response for `Authorization: Bearer <token>` usage in non-browser integrations.

## 3. Password & Enumeration Protections
- Passwords are hashed using `bcrypt` with a 72-byte UTF-8 ceiling (`_validate_password`).
- Failed logins trigger per-account 5-attempt lockout (`check_account_lockout`, `record_failed_login`) and in-memory IP sliding-window rate limiting (`_rl_store`). Note: in-memory rate limiting is per-worker; multi-worker production deployments should back rate limiting with shared storage (Phase 5).
- Duplicate signup returns a generic `400` response without confirming whether the email is already registered.
- Password recovery (`BE-01`) remains intentionally disabled (`503`) until Phase 3, Task 3.

## 4. Production `SECRET_KEY` Enforcement
`services/security.py:configure_app_security(app)` enforces that when `CAREERWAVE_ENV=production` or `FLASK_ENV=production`, a persistent `CAREERWAVE_SECRET_KEY` (or `SECRET_KEY`) of at least 32 characters must be set; otherwise application startup fails fast with `RuntimeError`.
