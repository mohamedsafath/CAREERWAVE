# Secure Password Recovery Design (Phase 3, Task 3)

**Current Status:** Intentionally disabled (`HTTP 503`) on `/api/auth/forgot-password` and `/api/auth/reset-password` until verified email delivery is implemented.

---

## 1. Proposed Secure Recovery Sequence

```mermaid
sequenceDiagram
    participant U as Student
    participant API as auth.py (/forgot-password, /reset-password)
    participant DB as database.py (otp_codes, users)
    participant Mail as EmailProvider (SMTP / Mock in CI)
    U->>API: POST /api/auth/forgot-password {email}
    API->>API: Throttle by IP + normalized email
    API->>DB: Lookup user (never reveal existence)
    opt User exists
        API->>DB: Store SHA-256(token) + 15m expiry + used=0
        API->>Mail: Send single-use reset link/token
    end
    API-->>U: 200 Generic confirmation (no token in body/logs)
    U->>API: POST /api/auth/reset-password {token, new_password}
    API->>API: Validate password policy (_validate_password)
    API->>DB: Verify SHA-256(token), not expired, used=0, attempts < 5
    API->>DB: Update bcrypt password hash, mark used=1, revoke session_token
    API-->>U: 200 Password reset successful
```

## 2. Security Requirements
- **Token Generation:** `secrets.token_urlsafe(32)` (256-bit entropy); store only `hashlib.sha256` digest in `otp_codes`.
- **Single-Use & Expiry:** 15-minute TTL, `used` flag, max 5 verification attempts per token.
- **Session Revocation:** Clear `users.session_token` and `session_expires_at` on successful reset.
- **Offline Testing:** Inject a mock `EmailProvider` in `pytest` so no real emails or paid services are used in CI.
