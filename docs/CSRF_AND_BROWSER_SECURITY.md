# CareerWave CSRF and Browser Security

## 1. Double-Submit CSRF Protection
- `services/security.py:enforce_csrf_before_request()` runs on `@app.before_request`.
- Whenever a request uses cookie authentication (`session_token` cookie present, no `Authorization: Bearer` header) on a state-changing method (`POST`, `PUT`, `PATCH`, `DELETE`), it requires `X-CSRF-Token` header to match the `csrf_token` cookie using `hmac.compare_digest`.
- Login (`/api/auth/login`) and signup (`/api/auth/signup`) are exempt; `GET /api/auth/csrf-token` issues/refreshes the `csrf_token` cookie.
- Frontend pages (`script.js:cwGetCsrfToken()`, `profile.html`, `admin.html`, `counselor.html`, `resume.html`, `cwi.html`, `index.html`) send `credentials: 'include'` and `X-CSRF-Token` on mutations.

## 2. Security Headers & CORS
- `apply_security_headers(response)` sets:
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Cache-Control: no-store, private` on `/api/` responses
- `CORS(app, supports_credentials=True)` avoids wildcard `*` with credentials.

## 3. XSS & Frontend Hygiene
- Removed all `localStorage` `authToken` and `Authorization: Bearer` usage across all HTML/JS files.
- Removed legacy `data.password` rendering in `script.js`.
- Added `cwEscapeHtml()` in `script.js` and escaped dynamic recommendation/CWI strings before `innerHTML` insertion.
