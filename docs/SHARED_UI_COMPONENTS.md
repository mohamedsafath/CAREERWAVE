# Shared UI Components (`theme-common.css` & `script.js`)

- **Layout:** `.cw-container`, `.cw-section`, `.cw-stack`, `.cw-grid`, `.cw-card`
- **Buttons:** `.cw-btn`, `.cw-btn-primary`, `.cw-btn-secondary`, `.cw-btn-outline`, `.cw-btn-danger` (with `:focus-visible`, `:disabled`, and `[aria-busy="true"]` states)
- **Forms:** `.cw-field`, `.cw-label`, `.cw-input`, `.cw-select`, `.cw-form-error`
- **Alerts & States:** `.cw-alert`, `.cw-alert-success`, `.cw-alert-error`, `.cw-alert-warning`, `.cw-alert-info`, `.cw-empty`, `.cw-spinner`
- **Navigation & Profile (`script.js`):**
  - `initActiveNav()` highlights matching current page links with `.cw-nav-active` and `aria-current="page"`.
  - `initDropdownEscape()` adds `aria-haspopup="true"`, `aria-expanded` state updates, and `Escape`-key dismissal returning focus to `#profile_icon`.
  - `cwShowAlert(container, message, type)` and `cwSetLoading(button, isLoading, loadingText)` provide safe `textContent` status updates and loading indicators.
