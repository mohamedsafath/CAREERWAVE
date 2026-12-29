# CareerWave Frontend User Journeys

## Journey A — New Student
- `splash.html` -> `signup.html` -> `profile.html` -> `index.html` -> `recommend.html` -> `cwi.html` -> PDF download -> `logout.html`.
- **Friction Points:** 3-second splash redirect delay; `index.html` notification button calls missing `POST /api/send-notification`; `login.html` clips on `390x844` mobile screens.

## Journey B — Returning Student
- `login.html` -> `profile.html` -> `recommend.html` / `scout.html` / `counselor.html` -> `logout.html`.
- **Friction Points:** Inconsistent `<nav>` across tool pages; returning students on `fit_score.html` hit CSRF `403` when calling `POST /api/cwi` without `X-CSRF-Token`.

## Journey C — Invalid / Expired Session
- `script.js:validateSession()` and `handleAuthError()` redirect `401`/`403` responses cleanly to `login.html` without using `localStorage` `authToken`.

## Journey D — Password Recovery (`BE-01`)
- `forgot_password.html` cleanly displays the server's `503` unavailable message when `CAREERWAVE_PASSWORD_RESET_ENABLED=false` without falsely claiming an email was sent.

*Testing limitation: Interactive multi-step form clicks were verified via Flask integration tests and static/headless Chrome renders (`54` screenshots in `/tmp/cw_frontend_audit_screenshots/`); full Playwright multi-page click-through is planned for Task 4.6.*
