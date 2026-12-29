# Frontend Accessibility Audit (Target: WCAG 2.2 AA)

Generated from `scripts/audit_frontend.py` across all 18 HTML pages:

## Findings
- **Landmarks:** 14/18 pages lack `<main>`, and 17/18 pages lack `<nav>` (only `admin.html` includes `<nav>`).
- **Heading Hierarchy:** 12/18 pages lack an `<h1>` element (`admin.html`, `career_mindmap.html`, `counselor.html`, `dashboard.html`, `data_dashboard.html`, `forgot_password.html`, `login.html`, `logout.html`, `resume.html`, `signup.html`, `splash.html`, `user_survey.html`).
- **Form Labels:** 10 pages have inputs with `id` lacking matching `<label for="...">` associations — notably `fit_score.html` (`34` unlabeled inputs) and `resume.html` (`12` unlabeled inputs).
- **Images:** `0` `<img>` tags missing `alt` attributes across all 18 pages.
- **Dynamic Status & Focus:** `aria-live="polite"` regions are missing on loading spinners and toast/error containers; `prefers-reduced-motion` is not consistently respected.
