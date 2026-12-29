# Frontend Authentication Flow Verification

```mermaid
sequenceDiagram
    participant U as Student Browser
    participant FE as login.html / script.js
    participant API as Flask (/api/auth/*)
    U->>FE: Submit email + password
    FE->>API: POST /api/auth/login (credentials: include)
    API-->>FE: 200 + Set-Cookie session_token (HttpOnly), csrf_token
    FE->>API: GET /api/auth/me (credentials: include)
    API-->>FE: 200 {email, is_admin, profile}
    FE->>API: POST /api/cwi + X-CSRF-Token
    API-->>FE: 200 deterministic CWI
    FE->>API: POST /api/auth/logout + X-CSRF-Token
    API-->>FE: 200 session revoked + cookies cleared
```

- Verified via `tests/test_frontend_auth_contracts.py` and `tests/test_security_hardening.py`: zero `localStorage` `authToken` or `Bearer` headers, `503` disabled password recovery compatibility, and `401` rejection after logout.
