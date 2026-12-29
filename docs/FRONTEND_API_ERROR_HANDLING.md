# Frontend API Error Handling

- `cwExtractErrorMessage(data, fallback)` in `script.js` extracts standardized Task 3.4 `{error: {message}}`, legacy `{message}`, or string `{error}` payloads safely.
- `handleAuthError(response)` and `validateSession()` redirect to `login.html` strictly on HTTP `401` (expired/missing authentication), keeping HTTP `403` (CSRF/authorization denial) inline so users see actionable error messages without redirect loops.
- `cwShowAlert()` renders all error messages via `textContent` with `role="alert"` and `aria-live="polite"`.
