# Password Recovery Implementation (Phase 3, Task 3)

## 1. Architecture & Sequence

```mermaid
sequenceDiagram
    participant U as Student Browser
    participant API as auth.py (/forgot-password, /reset-password)
    participant Svc as password_recovery.py
    participant DB as database.py (password_reset_tokens, user_sessions)
    participant Mail as email_service.py (Disabled / Mock / SMTP)

    U->>API: POST /api/auth/forgot-password {email} + X-CSRF-Token
    API->>Svc: request_password_reset(email, remote_ip, provider)
    Svc->>Svc: Validate email + IP & account rate limit
    opt Eligible account exists
        Svc->>DB: create_password_reset_record(user_id, ttl=900s)
        DB-->>Svc: raw_token (secrets.token_urlsafe(32)), digest stored
        Svc->>Mail: send_email(email, subject, text, html)
    end
    API-->>U: 200 Generic acknowledgment (no token, no enumeration)
    U->>API: GET /forgot_password.html?token=...
    Note over U: JS extracts token into memory, strips URL via history.replaceState
    U->>API: POST /api/auth/reset-password {token, new_password, confirm_password}
    API->>Svc: complete_password_reset(...)
    Svc->>Svc: Validate password policy before touching token
    Svc->>DB: BEGIN IMMEDIATE -> verify digest, expiry, unused -> update password -> invalidate other tokens -> revoke all user_sessions
    API-->>U: 200 Password reset successful -> redirect to login.html
```

## 2. Database Schema & Migration
- **`password_reset_tokens`**: `id`, `user_id` (`REFERENCES users(id) ON DELETE CASCADE`), `token_digest` (`UNIQUE NOT NULL`, SHA-256 hex), `created_at`, `expires_at`, `consumed_at`, `invalidated_at`, `request_ip_hash`. Indexed on `user_id` and `expires_at`.
- **`user_sessions`**: `id`, `user_id` (`REFERENCES users(id) ON DELETE CASCADE`), `token_digest` (`UNIQUE NOT NULL`), `created_at`, `expires_at`, `revoked_at`. Indexed on `user_id` and `expires_at`.
- Non-destructive `CREATE TABLE IF NOT EXISTS` in `database.py:init_db()` preserves existing `users` and `otp_codes` tables.

## 3. API Contracts
- **`POST /api/auth/forgot-password`**:
  - Disabled by default (`CAREERWAVE_PASSWORD_RESET_ENABLED=false` or `DisabledEmailProvider`) -> `503`.
  - Validated & rate-limited -> `200` `{"success": true, "message": "If an eligible account is associated with this email address, password reset instructions will be sent."}`.
- **`POST /api/auth/reset-password`**:
  - Accepts `{"token": "...", "new_password": "...", "confirm_password": "..."}`.
  - Returns `200` on atomic reset + session revocation, `400` on invalid/expired/consumed token or weak password, `429` when rate-limited, `503` when disabled.

## 4. Security & Privacy Controls
- **No enumeration:** Identical `200` acknowledgment and consistent rate limits for existing and nonexistent emails.
- **No Host-header poisoning:** Reset links use `CAREERWAVE_PUBLIC_BASE_URL` (HTTPS required when `CAREERWAVE_ENV=production`).
- **Referrer & cache protection:** `/forgot_password.html`, `/api/auth/forgot-password`, and `/api/auth/reset-password` return `Referrer-Policy: no-referrer` and `Cache-Control: no-store, private`.
- **Rate-limiting limitation:** In-memory sliding-window buckets (`password_recovery._rl_buckets`) are per-worker; multi-worker production deployments should back rate limiting with shared storage (Phase 5).
