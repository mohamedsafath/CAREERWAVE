# CareerWave Frontend Page Inventory

**Audit Date:** 2026-12-29 | **Directory:** `CAREERWAVEE/CW/api/frontend/` (18 HTML, 2 JS, 3 CSS)

| File | URL | Auth | Primary Purpose | Status | Key Issues |
|---|---|---|---|---|---|
| `splash.html` | `/` / `/splash.html` | Public | 3s splash redirect to `index.html` or `login.html` | Functional with UX issues | 3s artificial delay; no `<h1>`/`<main>` |
| `login.html` | `/login.html` | Public | Cookie-based user login | Functional with UX issues | Mobile `390x844` right-edge card overflow; missing `<h1>`/`<main>` |
| `signup.html` | `/signup.html` | Public | Student registration | Functional with UX issues | Missing `<h1>`/`<main>`; 1 unlabeled input |
| `forgot_password.html` | `/forgot_password.html` | Public | Password reset request & link completion | Intentionally unavailable (`503` by default) | Missing `<h1>`/`<main>` |
| `logout.html` | `/logout.html` | Public | Logout confirmation | Functional with UX issues | Missing `<h1>`/`<main>` |
| `index.html` | `/index.html` | Cookie Auth | Main hub, survey launch & notifications | Partially implemented | Calls missing `POST /api/send-notification` (`404`); duplicate CSS import |
| `profile.html` | `/profile.html` | Cookie Auth | Student profile edit, logout & account deletion | Functional with UX issues | Missing `<main>`/`<nav>` |
| `user_survey.html` | `/user_survey.html` | Cookie Auth | 10th/12th marks & profile survey | Functional with UX issues | Duplicate CSS import; missing `<h1>`/`<main>` |
| `recommend.html` | `/recommend.html` | Cookie Auth | Career survey & recommendation results + PDF | Functional with UX issues | Duplicate CSS import; missing `<nav>` |
| `cwi.html` | `/cwi.html` | Cookie Auth | Deterministic CareerWave Index calculator | Functional with UX issues | Duplicate CSS import; 2 unlabeled inputs |
| `fit_score.html` | `/fit_score.html` | Cookie Auth | Multi-dimension fit score & CWI integration | Partially implemented | Calls `POST /api/cwi` without `credentials: 'include'` / `X-CSRF-Token`; 34 unlabeled inputs |
| `scout.html` | `/scout.html` | Cookie Auth | Scout AI streaming/fallback chat | Functional with UX issues | Duplicate CSS import; missing `<nav>` |
| `counselor.html` | `/counselor.html` | Cookie Auth | AI Career Counselor & study plan | Functional with UX issues | Missing `<h1>`/`<main>`/`<nav>`; external Google Fonts CDN |
| `resume.html` | `/resume.html` | Cookie Auth | 10-step resume builder + AI enhance + jsPDF | Functional with UX issues | 12 unlabeled inputs; duplicate CSS; external jsPDF CDN |
| `career_mindmap.html` | `/career_mindmap.html` | Cookie Auth | Interactive career mind map & async image | Functional with UX issues | Duplicate CSS; missing `<h1>`/`<main>` |
| `data_dashboard.html` | `/data_dashboard.html` | Cookie Auth | CWI & master synthetic demo analytics | Functional with UX issues | External Chart.js CDN stalls offline; duplicate CSS |
| `dashboard.html` | `/dashboard.html` | Cookie Auth | Legacy dashboard view | Obsolete or duplicate | Overlaps `data_dashboard.html`; 2 unlabeled inputs |
| `admin.html` | `/admin.html` | Admin Cookie | Admin user stats, promote/demote, delete | Functional with UX issues | Missing `<h1>`/`<main>`; 2 unlabeled inputs |
