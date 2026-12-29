# CareerWave Flask API Endpoint Inventory

**Total Registered URL Rules:** `58` (verified via `scripts/audit_backend.py` inspecting `app.url_map.iter_rules()`)  
**Summary Counts:** `17` Authenticated/Admin routes | `41` Public/Unauthenticated routes (including `2` static/frontend routes and `2` intentionally disabled `503` recovery routes).

---

## 1. Auth Blueprint (`/api/auth/*` — `routers/auth.py`, 14 routes)

| Route | Method | Auth | Authz | Status | Notes |
|---|---|---|---|---|---|
| `/api/auth/signup` | POST | Public | — | Functional | Rate-limited (5/60s); sets `httpOnly` cookie + returns JSON `token`. |
| `/api/auth/login` | POST | Public | — | Functional | Rate-limited (10/60s) + 5-failure lockout; sets `httpOnly` cookie + returns `token`. |
| `/api/auth/logout` | POST | Token/Cookie | Self | Functional | Invalidates session token & clears cookie. |
| `/api/auth/me` | GET | Authenticated | Self | Functional | Returns email, `is_admin`, and profile (`401` if unauth). |
| `/api/auth/profile` | GET, PUT | Authenticated | Self | Functional | Reads/updates own profile (`401` if unauth). |
| `/api/auth/delete-account` | DELETE | Authenticated | Self | Functional | Cascading delete of user, profile, counselor_history (`401` if unauth). |
| `/api/auth/forgot-password` | POST | Public | — | Disabled (`503`) | Intentionally disabled pending verified email delivery. |
| `/api/auth/reset-password` | POST | Public | — | Disabled (`503`) | Intentionally disabled pending verified email delivery. |
| `/api/auth/health` | GET | Public | — | Functional | Returns auth service status. |
| `/api/auth/admin-check` | GET | Authenticated | Admin | Functional | `401` unauth, `403` non-admin. |
| `/api/auth/admin/stats` | GET | Authenticated | Admin | Functional | Aggregate user/profile counts. |
| `/api/auth/admin/users` | GET | Authenticated | Admin | Functional | Lists users + profile summaries (`403` non-admin). |
| `/api/auth/admin/promote` | POST | Authenticated | Admin | Functional | Promotes user by email. |
| `/api/auth/admin/demote` | POST | Authenticated | Admin | Functional | Demotes user by email (blocks self-demotion). |
| `/api/auth/admin/delete-user` | POST | Authenticated | Admin | Functional | Deletes user by `user_id` (blocks self-deletion). |

---

## 2. Core App Routes (`app.py`, 29 routes)

| Route | Method | Auth | Authz | Status | Notes |
|---|---|---|---|---|---|
| `/`, `/<path:filename>`, `/frontend/<path:filename>` | GET | Public | — | Functional | Serves frontend HTML/CSS/JS. |
| `/healthz` | GET | Public | — | Functional | Liveness + feature flags (no secrets). |
| `/survey/<category>` | GET | Public | — | Functional | Returns 14 questions for `STEM`, `CREATIVE`/`ARTS`, `FINANCE`, `MEDICAL`. |
| `/recommend` | POST | Authenticated | Self | Functional | Validated 10–14Q survey -> rule/experimental ML bundle. |
| `/recommend/feedback` | POST | Optional | Self | Functional | Saves `+1`/`-1` rating (`user_id` null if anonymous). |
| `/api/feedback-summary` | GET | Authenticated | Admin | Functional | Returns aggregated ratings (`403` non-admin). |
| `/api/scout` | POST | Authenticated | Self | Partial | `401` if unauth; exception branch returns HTTP `200` with `{e}` leak. |
| `/api/cwi` | POST | Public | — | Functional | Validated deterministic CWI (`0–100`) across 4 categories. |
| `/api/predict-cwi` | POST | Public | — | Functional | Direct 11-feature `xgb_cwi_pipeline.pkl` (`503` if absent). |
| `/api/career-data` | GET | Public | — | Functional | Returns dataset means or `50` defaults. |
| `/api/cwi-dashboard`, `/api/master-dashboard` | GET | Public | — | Functional | Serves labeled `SYNTHETIC_DEMO_AGGREGATE` fixtures. |
| `/api/career-mindmap`, `/api/career-mindmap-list` | GET | Public | — | Functional | Static JSON/template career mindmaps. |
| `/api/career-mindmap-image*` (3 routes) | GET | Public | — | Partial | Unbounded in-memory `task_manager` store. |
| `/download/pdf*` (3 routes) | POST, GET | **Public (Gap)** | **None** | Partial | Unauthenticated PDF generation & un-scoped `task_id` retrieval; `fpdf2` warnings. |
| `/recommend/profile` | POST | Public | — | Functional | Generates Google Search URLs (XSS-sanitized). |
| `/resume/enhance`, `/recommend/dynamic`, `/counselor/ask`, `/chat` | POST | **Public (Gap)** | **None** | Partial | Unauthenticated LLM/AI endpoints (API abuse risk). |
| `/career/insights/<career_name>` | GET | Public | — | Functional | Uses `llm_client` with offline fallback. |

---

## 3. Counselor (`routers/counselor.py`, 6 routes) & Fit Score (`routers/fit_score.py`, 9 routes)

| Route | Method | Auth | Authz | Status | Notes |
|---|---|---|---|---|---|
| `/counselor/top-career`, `/counselor/history/clear`, `/counselor/chat` | GET, POST | Authenticated | Self | Functional | `401` if unauth; uses `user['id']` history. |
| `/counselor/profile-analysis`, `/counselor/ask-question` | POST | **Public (Gap)** | **None** | Partial | Unauthenticated AI calls; `request.get_json()` without `silent=True`. |
| `/counselor/career-info/<career_name>` | GET | Public | — | Functional | Uses `generate_career_insights`. |
| `/fit-score/report/<career>`, `dimensions`, `adaptive-questions`, `growth-potential/<career>`, `comparison`, `confidence-level`, `health` | GET, POST | Public | — | Functional | Stateless fit calculations. |
| `/fit-score/track-behavior`, `/fit-score/behavioral-insights/<student_id>` | POST, GET | **Public (Gap)** | **None (IDOR)** | Partial | Any unauthenticated caller can read/write any `student_id`. |
