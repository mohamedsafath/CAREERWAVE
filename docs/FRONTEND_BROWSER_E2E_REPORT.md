# CareerWave Frontend Browser End-to-End Verification Report

**Date:** 2026-12-29  
**Branch:** `careerwave/production-readiness`  
**Browser Runtime:** Playwright `1.66.1` (`pytest-playwright==0.10.0`, `axe-playwright-python==0.1.10`) with Chromium `161.0.8219.4` (Headless Shell `v1260`) on macOS ARM64 (`ubuntu-latest` CI job configured in `.github/workflows/ci.yml`)  
**Suite:** `CAREERWAVEE/tests/e2e/` (`12 passed in 11.99s`)

## 1. Environment Isolation

- Ephemeral Werkzeug `make_server` Flask instance bound to `127.0.0.1:<random_port>`.
- Unique temporary SQLite database per pytest session (`CAREERWAVE_DB_PATH`).
- Empty `GROQ_API_KEY` and `OPENAI_API_KEY` (verifies deterministic offline fallback without external LLM calls).
- Experimental ML disabled (`CAREERWAVE_ENABLE_EXPERIMENTAL_ML=0`).
- Password recovery disabled (`503`) unless explicitly testing mock delivery.
- Production cookie flags disabled locally for HTTP `127.0.0.1` (`CAREERWAVE_SESSION_COOKIE_SECURE=0`).

## 2. Suite Inventory & Results

| Test File | Test Case | Scope Verified | Status |
|---|---|---|---|
| `tests/e2e/test_e2e_pages_and_viewports.py` | `test_all_18_pages_render_without_console_or_network_errors` | All 18 HTML pages (`splash`, `login`, `signup`, `forgot_password`, `logout`, `index`, `profile`, `user_survey`, `recommend`, `cwi`, `fit_score`, `scout`, `counselor`, `resume`, `career_mindmap`, `data_dashboard`, `dashboard`, `admin`) loaded as authenticated admin; 0 uncaught `pageerror`, 0 `>=500` responses, 0 missing local assets | PASS |
| `tests/e2e/test_e2e_pages_and_viewports.py` | `test_genuine_viewport_widths_and_no_mobile_login_clipping` | Exact `window.innerWidth` (`1920`, `1440`, `1280`, `768`, `390`, `360`, `320`), `0` horizontal overflow on `login.html`, `index.html`, `recommend.html`, `cwi.html`, `data_dashboard.html`, `admin.html`, login card fully within viewport | PASS |
| `tests/e2e/test_e2e_journeys_and_tools.py` | `test_complete_student_journey_and_pdf_download` | Signup (`201`) -> `profile.html` update (`PUT /api/auth/profile` `200`) & reload persistence -> `recommend.html` 4-category surveys (`STEM`, `MEDICAL`, `ARTS`, `FINANCE`) -> real browser async PDF download (`%PDF-` header, `%%EOF` trailer) -> `cwi.html` calculation -> `scout.html` fallback & XSS neutralization -> `dashboard.html` -> `data_dashboard.html?tab=trends#summary` redirect & `SYNTHETIC` provenance -> `forgot_password.html` `503` message -> `logout.html` session end | PASS |
| `tests/e2e/test_e2e_journeys_and_tools.py` | `test_admin_tools_and_role_authorization` | Non-admin student blocked from `admin.html` (`403` / `/api/admin/users` `403`); admin views overview, `User Management`, `Tools`, `career_mindmap.html`, `resume.html`, `counselor.html`, `fit_score.html` | PASS |
| `tests/e2e/test_e2e_cdn_and_accessibility.py` | `test_cdn_blocked_offline_resilience` | Aborted `cdn.jsdelivr.net`, `cdnjs.cloudflare.com`, `fonts.googleapis.com`, `fonts.gstatic.com`, `cdn-icons-png.flaticon.com` requests; `data_dashboard.html` renders `#dashboardTableFallback` with 20,000 synthetic records, `fit_score.html` & `resume.html` render cleanly, `profile-avatar.svg` loads locally | PASS |
| `tests/e2e/test_e2e_cdn_and_accessibility.py` | `test_axe_accessibility_and_keyboard_navigation` | `axe-core` scan (0 `critical` violations on `login.html`, `index.html`, `cwi.html`, `data_dashboard.html`), `Tab` focus into `#loginEmail`, `#profile_icon` keyboard activation & `Escape` focus return | PASS |
| `tests/e2e/test_e2e_cdn_and_accessibility.py` | `test_browser_security_session_isolation_and_csrf` | Separate Playwright `BrowserContext` isolation; unauthenticated `GET /api/auth/me` -> `401`; `localStorage` contains zero session tokens; unauthenticated `POST /api/cwi` -> `401` | PASS |

## 3. Real Defects Discovered & Resolved During Browser Testing

1. **Optional numeric profile fields failing `PUT /api/auth/profile` (`400`):** Submitting `profile.html` with empty `marks_10th` or `marks_12th` sent `""` to `update_profile()`, raising `ValueError` on `float("")`. Fixed in `CAREERWAVEE/CW/api/database.py` (treat empty/whitespace optional marks as `None`) and `CAREERWAVEE/CW/api/frontend/profile.html` (normalize empty mark inputs to `null`).
2. **`FE-08` (`critical` axe `select-name` violation on `cwi.html`):** `window.onload` in `CAREERWAVEE/CW/api/frontend/script.js` called `form.querySelector('label').replaceWith(careerSelect)`, stripping `<label id="careerLabel">` and leaving `<select name="career">` without an accessible name. Fixed in `script.js` by replacing only the inner `<input name="career">`, setting `id="cwiCareerSelect"`, `for="cwiCareerSelect"`, and `aria-label="Career Name"`.
3. **`FE-09` (non-focusable `#profile_icon` on `Escape` return):** `profileIcon` (`<img>`) lacked `tabindex="0"`, `role="button"`, and `Enter`/`Space` activation, causing `profileIcon.focus()` on `Escape` to fail silently. Fixed in `CAREERWAVEE/CW/api/frontend/script.js` inside `initDropdownEscape()`.
