# CareerWave Frontend Issue Register

| ID | Severity | Page(s) | Observed Behavior | Expected Behavior | Target Task |
|---|---|---|---|---|---|
| `FE-01` | **P0** | `index.html:492` | Calls missing `POST /api/send-notification` (`404`) | Remove dead notification call or implement/gate cleanly | **Resolved (Task 4.4)** |
| `FE-02` | **P0** | `fit_score.html:1750` | Calls `POST /api/cwi` without `credentials: 'include'` or `X-CSRF-Token` (`403`) | Use `cwGetCsrfToken()` + `credentials: 'include'` | **Resolved (Task 4.4)** |
| `FE-03` | **P1** | `fit_score.html` (34), `resume.html` (12), 8 others | Inputs lack `<label for>` associations; 14/18 pages lack `<main>` | Add semantic `<main>`, `<nav>`, `<h1>`, and `<label for>` | **Resolved (Task 4.3)** |
| `FE-04` | **P1** | `login.html` (verified at `390x844`) | Login card clips off right edge on mobile `390x844` | Constrain card `max-width: 100%` + responsive padding | **Resolved (Task 4.3)** |
| `FE-05` | **P2** | 10 HTML pages | Duplicate `theme-common.css` + `theme-common.css?v=20260314fix1` | Consolidate to a single versioned stylesheet import | **Resolved (Task 4.2)** |
| `FE-06` | **P2** | `dashboard.html` vs `data_dashboard.html` | Duplicate dashboard pages; external CDN stalls offline | Consolidate/redirect `dashboard.html` and guard CDN timeouts | **Resolved (Task 4.5)** |
| `FE-07` | **P3** | All 18 pages | Inline `<style>`/`<script>` duplication; missing `aria-live` | Extract shared design tokens and status banners | **Resolved (Task 4.2 tokens + Task 4.3 ARIA/reduced-motion)** |
| `FE-08` | **P1** | `cwi.html` / `script.js:707` | `window.onload` replaced `<label id="careerLabel">` with bare `<select name="career">`, triggering critical axe `select-name` | Preserve `<label id="careerLabel" for="cwiCareerSelect">` and `aria-label="Career Name"` | **Resolved (Task 4.6)** |
| `FE-09` | **P2** | All navbar pages (`script.js:160`) | `#profile_icon` `<img>` lacked `tabindex="0"`, `role="button"`, and `Enter`/`Space` handler, preventing `Escape` focus return | Add `tabindex="0"`, `role="button"`, and keyboard activation in `initDropdownEscape()` | **Resolved (Task 4.6)** |
