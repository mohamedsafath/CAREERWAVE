# Frontend Accessibility Test Report

- **Automated Structural Suite (`tests/test_frontend_accessibility.py`):**
  - `test_all_pages_have_main_h1_labels_and_alt`: Verified all `18` HTML pages have `0` images missing `alt`, `0` unlabeled inputs, and `<main>` + `<h1>` on all `17` non-splash pages.
  - `test_reduced_motion_and_focus_indicators_in_theme_css`: Verified `@media (prefers-reduced-motion: reduce)`, `:focus-visible`, and `.cw-skip-link` in `theme-common.css`.
- **Responsive Contract Suite (`tests/test_responsive_contracts.py`):**
  - Verified `<meta name="viewport">` on all `18` pages, responsive containers, `@media (max-width: 768px)`, and `@media (max-width: 480px)` auth card rules.
