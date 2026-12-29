# Frontend Error State Guide

- All interactive tools use `cwExtractErrorMessage(data, fallback)` to surface Task 3.4 standardized `{error: {message}}` responses safely via `textContent` (`cwShowAlert`).
- `handleAuthError()` redirects strictly on HTTP `401` (expired/missing authentication), keeping HTTP `403` (CSRF/authorization denial) inline.
- Network timeouts (`AbortController`) reset loading buttons in `finally` blocks so users can retry without refreshing.
