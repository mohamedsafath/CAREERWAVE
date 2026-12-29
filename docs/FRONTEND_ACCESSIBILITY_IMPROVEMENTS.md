# Frontend Accessibility Improvements (Phase 4, Task 3)

## 1. Semantic Landmarks & Primary Headings (`FE-03`)
- Added `<main id="main-content">` and `<h1>` to all `17` non-splash HTML pages (`splash.html` intentionally kept as minimal redirect page).
- Added `.cw-skip-link` and `:focus-visible` outlines (`2px solid var(--cw-accent)`) in `theme-common.css`.

## 2. Form Labels & Accessible Names (`FE-03`)
- Associated `<label for="...">` and `aria-label` across all `18` pages, reducing unlabeled inputs from `55+` (including `34` in `fit_score.html` and `12` in `resume.html`) down to **`0`** (`test_all_pages_have_main_h1_labels_and_alt`).
- Added `aria-label="Show or hide password"` on eye-toggle buttons and `role="alert" aria-live="polite"` on auth error containers.

## 3. Reduced Motion & Contrast
- Added `@media (prefers-reduced-motion: reduce)` in `theme-common.css` to disable nonessential transitions/animations.
- Preserved high-contrast dark navy (`#0f1117`) / slate (`#1a1e2e`) / off-white (`#f2f7ff`) / cyan (`#3ec9e7`) tokens.
- *Limitation:* No automated axe-core or assistive-technology screen-reader run was performed locally (Playwright/axe-core are not installed in `.venv`); structural compliance is verified via `test_frontend_accessibility.py` and `audit_frontend.py`.
