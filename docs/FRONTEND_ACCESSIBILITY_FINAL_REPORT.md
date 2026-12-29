# CareerWave Frontend Accessibility Final Report

**Date:** 2026-12-29  
**Standard Target:** WCAG 2.2 AA  
**Verification:** Static contract tests (`tests/test_frontend_accessibility.py` — `18/18` pages) + live Playwright `axe-playwright-python==0.1.10` (`test_axe_accessibility_and_keyboard_navigation`)

## 1. Automated `axe-core` Live Browser Audit

| Page | Critical Violations (Initial Run) | Critical Violations (Final Run) | Notes |
|---|---|---|---|
| `login.html` | 0 | 0 | Valid landmarks, labels, contrast |
| `index.html` | 0 | 0 | Onboarding modal dismissible via `#obSkip`; navbar `#profile_icon` keyboard-accessible |
| `cwi.html` | 1 (`select-name`) | 0 | Fixed `FE-08` in `script.js`: preserved `<label id="careerLabel" for="cwiCareerSelect">` and `aria-label="Career Name"` |
| `data_dashboard.html` | 0 | 0 | Chart + fallback table accessible |

## 2. Keyboard Navigation & Focus Management

- `Tab` from `login.html` lands on `#loginEmail`.
- `#profile_icon` now receives `tabindex="0"`, `role="button"`, and `Enter`/`Space` activation in `initDropdownEscape()` (`FE-09`).
- Pressing `Escape` while `#profile_dropdown` is open closes the menu, sets `aria-expanded="false"`, and returns focus cleanly to `#profile_icon`.
- `:focus-visible` outlines and `@media (prefers-reduced-motion: reduce)` rules remain active in `theme-common.css`.

## 3. Scope & Honest Conformance Note

- Zero `critical` `axe-core` violations on tested core entry/interactive pages and zero unlabeled form inputs across all `18` HTML files. Full human screen-reader (VoiceOver/NVDA) testing across every remaining secondary route is recommended as ongoing QA maintenance rather than claimed here without manual assistive-technology testing.
