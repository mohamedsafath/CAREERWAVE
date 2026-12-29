# CareerWave Frontend Design System Plan (Task 4.2)

- **Preserve Identity:** Keep CareerWave's dark navy/slate surface (`#0f1117`, `#1a1e2e`) and cyan-teal accent (`#3ec9e7`, `#00838f`) while unifying light/dark inconsistencies across pages.
- **Design Tokens (`theme-common.css`):** Standardize `--cw-bg`, `--cw-surface`, `--cw-border`, `--cw-accent`, `--cw-text`, `--cw-muted`, `--cw-danger`, `--cw-success`, `--cw-radius`, and `--cw-space-*`.
- **Shared Components:** Unified responsive `<nav>` + profile dropdown, standardized `.cw-card`, `.cw-btn`, `.cw-input`, `.cw-alert` (`role="status"` / `aria-live="polite"`), and loading spinner states.
- **Technology Choice:** Keep vanilla HTML5/CSS3/ES6 JS (no React rewrite) to preserve Flask static serving and zero build-step CI simplicity.
