# CareerWave Backend Security Audit

**Date:** 2026-12-29  
**Scope:** Authentication, Session Management, Authorization/IDOR, CSRF/XSS/CORS, and Security Headers.

---

## 1. Authentication Flow

```mermaid
sequenceDiagram
    participant C as Client Browser
    participant A as routers/auth.py
    participant DB as database.py (SQLite)
    C->>A: POST /api/auth/login (email, password)
    A->>A: _check_rate_limit("login") [10/60s per IP]
    A->>DB: check_account_lockout(email) [5 failures -> 15m lock]
    A->>DB: authenticate_user() [bcrypt.checkpw]
    DB-->>A: create_session_token() [secrets.token_hex(32), 7d TTL]
    A-->>C: 200 JSON (email, token) + Set-Cookie session_token (httpOnly, SameSite=Lax)
```

---

## 2. Verified Findings

1. **Authentication & Password Hashing:**
   - Uses `bcrypt` (`bcrypt.hashpw` with auto-generated salt) and enforces `<= 72` UTF-8 bytes, `>= 8` chars, uppercase, digit, and special character (`_validate_password`).
   - Emails are normalized (`lower().strip()`). Login returns generic `'Invalid email or password'` (`401`) on failure, and locks after 5 consecutive failures (`failed_logins`).
   - **Gap:** `signup` returns `409` with `'Email already registered'` (account enumeration risk), and `SECRET_KEY` is not set on `app.config` (`secret_key_configured: false`).
2. **Session Management:**
   - `session_token` cookie is `httpOnly`, `SameSite=Lax`, `max_age=7 days`, and `secure=True` when `CAREERWAVE_SECURE_COOKIES=true` or `request.is_secure`.
   - **Gap:** `signup` and `login` also return the raw `token` in the JSON body, and frontend JS stores it in `localStorage` (`authToken`), increasing blast radius if XSS occurs.
3. **Authorization & IDOR (Verified via `test_client()`):**
   - Admin routes (`/api/auth/admin/*`, `/api/feedback-summary`) properly return `401` (unauth) and `403` (non-admin).
   - **Confirmed Gaps:** `/fit-score/track-behavior` (`200` unauth) and `/fit-score/behavioral-insights/<student_id>` (`200` unauth) allow unauthenticated IDOR on any `student_id`; `/download/pdf/status/<task_id>` and `/download/pdf/result/<task_id>` have no `user_id` ownership check.
4. **CSRF, XSS, CORS & Security Headers:**
   - CORS is restricted to 4 localhost origins (`localhost:5050`, `127.0.0.1:5050`, `localhost:3000`, `localhost:8080`).
   - **Gap:** No CSRF token validation for cookie-authenticated `POST`/`PUT`/`DELETE` requests; `app.py` does not set `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, or `Cache-Control: no-store` on auth responses.
   - **Frontend XSS Surface:** `script.js` interpolates backend strings (`topCareer`, `safeStrength`, `reasons`, `expMl.predicted_career`) into `innerHTML`.
