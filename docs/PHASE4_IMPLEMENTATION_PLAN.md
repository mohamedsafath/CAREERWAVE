# Phase 4 Implementation Plan: Frontend Completion

Based on the actual pages under `CAREERWAVEE/CW/api/frontend/` (`splash.html`, `login.html`, `signup.html`, `forgot_password.html`, `logout.html`, `index.html`, `profile.html`, `user_survey.html`, `recommend.html`, `cwi.html`, `fit_score.html`, `scout.html`, `counselor.html`, `resume.html`, `career_mindmap.html`, `data_dashboard.html`, `dashboard.html`, `admin.html`, `script.js`, `dashboard.js`, `styles.css`, `theme-common.css`, `counselor.css`).

## Proposed Task Breakdown
1. **Task 4.1 — Frontend Page & User-Journey Audit:** Audit navigation, broken links, API payload contracts, and error/loading states across all 18 HTML pages.
2. **Task 4.2 — Design Consistency & Shared UI Components:** Unify navbar, profile dropdown, typography, and theme tokens (`theme-common.css`, `styles.css`) while preserving CareerWave's visual identity.
3. **Task 4.3 — Responsive Layouts & Accessibility:** Fix mobile/tablet breakpoints, keyboard navigation, ARIA labels, focus states, and color contrast.
4. **Task 4.4 — Auth, Survey, Recommendation & CWI Integration:** Verify cookie/CSRF flows, survey persistence, recommendation rendering, and CWI form validation states.
5. **Task 4.5 — Scout, Counselor, Resume, Mindmap, Dashboard & Admin UX:** Add explicit loading, empty, offline-fallback, and error states across interactive tools.
6. **Task 4.6 — Browser E2E Verification & Phase 4 Closure:** Execute end-to-end browser tests across desktop and mobile viewports before Phase 5.
