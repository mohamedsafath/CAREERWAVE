# Phase 4 Implementation Plan: Frontend Completion

Based on the actual pages under `CAREERWAVEE/CW/api/frontend/` (`splash.html`, `login.html`, `signup.html`, `forgot_password.html`, `logout.html`, `index.html`, `profile.html`, `user_survey.html`, `recommend.html`, `cwi.html`, `fit_score.html`, `scout.html`, `counselor.html`, `resume.html`, `career_mindmap.html`, `data_dashboard.html`, `dashboard.html`, `admin.html`, `script.js`, `dashboard.js`, `styles.css`, `theme-common.css`, `counselor.css`).

## Proposed Task Breakdown
1. **Task 4.1 — Frontend Page & User-Journey Audit (Complete):** Inventoried all 18 HTML, 2 JS, and 3 CSS files (`scripts/audit_frontend.py`), captured 54 baseline headless Chrome screenshots across 4 viewports, and logged `FE-01`–`FE-07` in `docs/FRONTEND_ISSUE_REGISTER.md`.
2. **Task 4.2 — Design Consistency & Shared UI Components:** Remove duplicate `theme-common.css` imports (`FE-05`), unify design tokens (`docs/FRONTEND_DESIGN_SYSTEM_PLAN.md`), and share navbar/profile/alert components.
3. **Task 4.3 — Responsive Layouts & Accessibility:** Fix `login.html` mobile `390x844` overflow (`FE-04`), add `<main>`, `<nav>`, `<h1>`, `<label for>` (`FE-03`), `aria-live`, and responsive table/chart wrappers.
4. **Task 4.4 — Auth, Survey, Recommendation & CWI Integration:** Fix `fit_score.html` missing CSRF/credentials on `POST /api/cwi` (`FE-02`) and remove/fix `index.html` dead `/api/send-notification` call (`FE-01`).
5. **Task 4.5 — Scout, Counselor, Resume, Mindmap, Dashboard & Admin UX:** Consolidate `dashboard.html` vs `data_dashboard.html` (`FE-06`), guard external CDN offline failures, and standardize Task 3.4 `{error: {message}}` UI feedback.
6. **Task 4.6 — Browser E2E Verification & Phase 4 Closure:** Execute end-to-end browser verification across desktop and mobile viewports before Phase 5.
