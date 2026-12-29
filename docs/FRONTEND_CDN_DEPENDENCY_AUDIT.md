# Frontend External CDN Dependency Audit

| Dependency | Pages | Status / Resilience |
|---|---|---|
| `cdn-icons-png.flaticon.com/512/149/149071.png` | 11 pages (previously) | **Eliminated:** Replaced with local `profile-avatar.svg` |
| `cdn.jsdelivr.net/npm/chart.js` | `data_dashboard.html` | **Deferred (`defer`):** Guarded with `typeof Chart !== 'undefined'` + `#dashboardTableFallback` HTML table |
| `cdnjs.cloudflare.com/.../html2pdf.bundle.min.js` | `counselor.html`, `fit_score.html` | **Deferred (`defer`):** Non-blocking; server-side `/download/pdf` remains available |
| `cdnjs.cloudflare.com/.../jspdf.umd.min.js` | `resume.html` | **Deferred (`defer`):** Falls back to `window.print()` if `window.jspdf` is unavailable |
| `fonts.googleapis.com` (`Inter`) | `counselor.html` | **Optional:** System-font fallback (`--cw-font-sans`) preserves readability offline |
