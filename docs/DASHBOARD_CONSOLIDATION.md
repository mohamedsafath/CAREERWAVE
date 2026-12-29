# Dashboard Consolidation (`FE-06` Resolved)

- **Canonical Dashboard:** `CAREERWAVEE/CW/api/frontend/data_dashboard.html`
- **Legacy Route:** `CAREERWAVEE/CW/api/frontend/dashboard.html` now cleanly redirects via `window.location.replace('data_dashboard.html' + search + hash)` with a fallback link (HTTP `200`, zero 404s, zero redirect loops).
- **Provenance & Accessibility:** `data_dashboard.html` displays explicit `SYNTHETIC_DEMO_AGGREGATE` / `SYNTHETIC_RULE_APPROXIMATION` provenance labeling, `role="status"` / `role="alert"` regions, a Retry button, and `#dashboardTableFallback` (`<table>`) so data remains readable even when `Chart.js` CDN is unavailable.
