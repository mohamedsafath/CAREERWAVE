# Frontend Viewport Verification Report

- **Test Environment:** Local Flask (`127.0.0.1:5057`, `/tmp/cw_p4t3_visual.db`), Google Chrome `159.0.8154.113` (`--headless=new`).
- **Browser Engine Limitation Observed:** On macOS, Chrome `--headless=new` enforces a `500px` minimum `NSWindow` `innerWidth` (verified via `--dump-dom` reporting `innerWidth=500` when `--window-size=390,844` was passed), so `--screenshot` crops a `500px` layout at `390px`/`320px`. True `<500px` viewport emulation requires Playwright/DevTools device emulation (scheduled for Task 4.6).
- **Verified Contracts:** All `18` pages include `<meta name="viewport" content="width=device-width, initial-scale=1.0">`, `theme-common.css` enforces `box-sizing: border-box` and `overflow-x: hidden`, and `login.html` / `signup.html` / `forgot_password.html` include mobile `@media (max-width: 480px)` rules and `.btn { margin: 0; }`.
