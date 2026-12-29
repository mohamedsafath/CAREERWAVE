# CareerWave Frontend Viewport Test Report

**Date:** 2026-12-29  
**Tooling:** Playwright Chromium `161.0.8219.4` (`test_genuine_viewport_widths_and_no_mobile_login_clipping`)  
**Previous Limitation Resolved:** Earlier macOS Chrome headless CLI clamped viewport width to `>= 500px`; Playwright `new_context(viewport=...)` genuinely enforces `< 500px` widths.

## 1. Verified Viewports

| Label | Requested Viewport | Measured `window.innerWidth` | Horizontal Overflow (`scrollWidth > innerWidth`) | Status |
|---|---|---|---|---|
| Wide Desktop | `1920 x 1080` | `1920` | None (`0px`) | PASS |
| Standard Desktop | `1440 x 900` | `1440` | None (`0px`) | PASS |
| Laptop | `1280 x 800` | `1280` | None (`0px`) | PASS |
| Tablet Portrait | `768 x 1024` | `768` | None (`0px`) | PASS |
| Standard Mobile | `390 x 844` | `390` | None (`0px`) | PASS |
| Android Mobile | `360 x 800` | `360` | None (`0px`) | PASS |
| Narrow Mobile | `320 x 568` | `320` | None (`0px`) | PASS |

## 2. Pages & Layout Checks

- **Authenticated Pages Verified Across All 7 Viewports:** `login.html`, `index.html`, `recommend.html`, `cwi.html`, `data_dashboard.html`, `admin.html`.
- **Mobile Login Card Bounding Box (`FE-04` regression check):** At `390x844`, `360x800`, and `320x568`, `.login-card` bounding box remained strictly inside `[0, window.innerWidth]` with `right <= innerWidth` and `left >= 0`.
- **Visual Inspection:** Reviewed captured PNGs in `/tmp/cw_e2e_screenshots/` (`login_390x844.png`, `data_dashboard_1440x900.png`, `admin_1440x900.png`).
