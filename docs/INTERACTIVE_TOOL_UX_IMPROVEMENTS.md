# Interactive Tool UX Improvements (Phase 4, Task 5)

- **Scout (`scout.html` & `script.js`):** Added `#scoutEmptyState`, `_scoutInFlight` duplicate-submission lock, `cwSetLoading(sendBtn, ...)` button disabling, `25s` `AbortController` timeout, `401` session handling, and `cwExtractErrorMessage()` error rendering.
- **Data Dashboard (`data_dashboard.html`):** Added `defer` Chart.js loading, `#dashboardTableFallback` accessible summary table, dynamic provenance badge, and a Retry button on fetch failure.
- **Resume (`resume.html`):** Deferred `jspdf.umd.min.js` and added `window.print()` fallback when offline.
- **Fit Score (`fit_score.html`), Counselor (`counselor.html`), Mindmap (`career_mindmap.html`), Admin (`admin.html`):** Replaced external avatar CDN with local `profile-avatar.svg`; preserved CSRF, ownership, and role checks.
