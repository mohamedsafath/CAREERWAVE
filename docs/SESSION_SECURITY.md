# CareerWave Session Security

## 1. Cookie Attributes
- `session_token`: `HttpOnly=True`, `SameSite=Lax`, `Path=/`, `Secure` when `request.is_secure` or `CAREERWAVE_SECURE_COOKIES=true`.
- `csrf_token`: `HttpOnly=False` (double-submit cookie readable by same-origin JS), `SameSite=Lax`, `Path=/`, `Secure` matching `session_token`.

## 2. Token Storage & Lifecycle
- `database.py:create_session_token(user_id)` generates a `secrets.token_urlsafe(32)` token, stores its SHA-256 hex digest (`_hash_session_token`) in `users.session_token`, and sets `session_expires_at` (7-day TTL).
- `database.py:get_user_by_token(token)` hashes the incoming token and checks `session_expires_at > datetime('now')`.
- `POST /api/auth/logout` and `DELETE /api/auth/delete-account` call `invalidate_session` (clearing `session_token` and `session_expires_at`), delete both cookies, and on account deletion call `purge_owner_tasks(user_id)`.
- Future password recovery (Phase 3, Task 3) will call `invalidate_session` / clear `session_token` on password reset.
