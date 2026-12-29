# CareerWave Frontend Release Readiness Checklist

**Branch:** `careerwave/production-readiness`  
**Date:** 2026-12-29

| Criterion | Verification Evidence | Status |
|---|---|---|
| All 18 HTML pages render without uncaught JS errors or `>= 500` responses | `test_all_18_pages_render_without_console_or_network_errors` | PASS |
| Genuine mobile (`390x844`, `360x800`, `320x568`), tablet (`768x1024`), and desktop (`1280`–`1920`) viewports have zero horizontal overflow | `test_genuine_viewport_widths_and_no_mobile_login_clipping` | PASS |
| `FE-01`–`FE-09` resolved & regression-tested | `docs/FRONTEND_ISSUE_REGISTER.md` + `tests/` + `tests/e2e/` | PASS |
| Complete student journey (signup -> profile -> 4-category survey -> PDF download -> CWI -> Scout -> Dashboard -> Logout) | `test_complete_student_journey_and_pdf_download` | PASS |
| Role-based admin authorization & CSRF/HttpOnly cookie isolation | `test_admin_tools_and_role_authorization`, `test_browser_security_session_isolation_and_csrf` | PASS |
| External CDN outage fallback (`Chart.js`, `html2pdf`, `jsPDF`, Fonts, local SVG avatars) | `test_cdn_blocked_offline_resilience` | PASS |
| Automated `axe-core` critical scan & keyboard navigation (`Tab`, `Enter`/`Space`, `Escape`) | `test_axe_accessibility_and_keyboard_navigation` | PASS |
| Dev browser deps isolated from `requirements.txt` | `requirements-dev.txt` vs `requirements.txt` | PASS |
| Remote CI executes both Python offline tests and Playwright `browser-e2e` job | `.github/workflows/ci.yml` | PASS |
