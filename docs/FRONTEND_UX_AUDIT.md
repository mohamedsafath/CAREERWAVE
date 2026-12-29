# CareerWave Frontend UX & Architecture Audit

## Sitemap

```mermaid
flowchart TD
    Splash[splash.html] --> Login[login.html]
    Splash --> Index[index.html]
    Login --> Signup[signup.html]
    Login --> Forgot[forgot_password.html]
    Login --> Index
    Index --> Survey[user_survey.html]
    Index --> Recommend[recommend.html]
    Index --> CWI[cwi.html]
    Index --> FitScore[fit_score.html]
    Index --> Scout[scout.html]
    Index --> Counselor[counselor.html]
    Index --> Resume[resume.html]
    Index --> Mindmap[career_mindmap.html]
    Index --> DataDash[data_dashboard.html]
    Index --> Profile[profile.html]
    Profile --> Admin[admin.html]
    Profile --> Logout[logout.html]
```

## Key UX & Performance Observations
- **Duplicate CSS Imports:** 10 pages import both `theme-common.css` and `theme-common.css?v=20260314fix1`, causing redundant network/parse overhead.
- **External CDN Dependencies:** `Chart.js` (`cdn.jsdelivr.net`), `html2pdf.js` & `jspdf` (`cdnjs.cloudflare.com`), and Google Fonts (`fonts.googleapis.com`) can stall or fail on slow/offline student connections (verified by headless Chrome 15s timeout on `data_dashboard.html` before `--virtual-time-budget`).
- **Offline / Fallback Clarity:** `recommend.html` (`script.js`) clearly labels experimental ML as exploratory; `data_dashboard.html` and `dashboard.html` should ensure synthetic demo badges remain prominent across all charts.
