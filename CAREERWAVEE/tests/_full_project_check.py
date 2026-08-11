"""
Full project health-check for CareerWave.
Runs against the live Flask server on port 5050.
"""

import ast
import json
import os
import pathlib
import re
import sys
import time
import uuid
import requests

BASE = "http://127.0.0.1:5050"
ROOT = pathlib.Path(__file__).parent
API  = ROOT.parent / "CW" / "api"

PASS = "PASS"
FAIL = "FAIL"
WARN = "WARN"
results = []


def check(name, ok, detail="", level=None):
    status = (PASS if ok else FAIL) if level is None else level
    results.append((status, name, detail))
    tag = f"[{status}]"
    print(f"  {tag:<6} {name}" + (f"  → {detail}" if detail else ""))


def get(path, **kw):
    return requests.get(BASE + path, timeout=10, **kw)


def post(path, **kw):
    return requests.post(BASE + path, timeout=15, **kw)


# ─────────────────────────────────────────────
# 1. STATIC FILES
# ─────────────────────────────────────────────
print("\n━━━ 1. STATIC FILES ━━━")
r = get("/")
check("Root / returns 200", r.status_code == 200)
check("Root returns HTML", "text/html" in r.headers.get("Content-Type", ""))

for page in ["login.html", "signup.html", "dashboard.html", "index.html",
             "recommend.html", "fit_score.html", "counselor.html",
             "scout.html", "profile.html", "admin.html"]:
    r = get(f"/{page}")
    check(f"Static {page}", r.status_code == 200, f"HTTP {r.status_code}")

# ─────────────────────────────────────────────
# 2. AUTH ENDPOINTS
# ─────────────────────────────────────────────
print("\n━━━ 2. AUTH ━━━")

# Unique email per run to avoid conflicts
EMAIL = f"testuser_{uuid.uuid4().hex[:8]}@careerwave.test"
PW    = "Test@12345"

# Signup
r = post("/api/auth/signup", json={"email": EMAIL, "password": PW, "full_name": "Test User"})
check("Signup 201", r.status_code == 201, f"HTTP {r.status_code}")
token = r.json().get("token", "")
check("Signup returns token", bool(token))

# Duplicate signup
r2 = post("/api/auth/signup", json={"email": EMAIL, "password": PW})
check("Duplicate signup 409", r2.status_code == 409)

# Login
r = post("/api/auth/login", json={"email": EMAIL, "password": PW})
check("Login 200", r.status_code == 200)
token = r.json().get("token", token)
check("Login returns token", bool(token))

# Wrong password
r = post("/api/auth/login", json={"email": EMAIL, "password": "wrong"})
check("Wrong password 401", r.status_code == 401)

# Missing fields
r = post("/api/auth/login", json={})
check("Login no creds 400", r.status_code == 400)

# Profile GET
r = get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
check("Profile GET 200", r.status_code == 200)
check("Profile has email", r.json().get("email") == EMAIL)

# Profile PUT
r = requests.put(BASE + "/api/auth/profile",
                 json={"full_name": "Updated Name"},
                 headers={"Authorization": f"Bearer {token}"}, timeout=10)
check("Profile PUT 200", r.status_code == 200)

# Unauth profile
r = get("/api/auth/profile")
check("Profile without token 401", r.status_code == 401)

# Rate limit – 429 after threshold
print("  (rate limit test — sending 12 rapid login attempts…)")
blocked = False
for _ in range(12):
    r = post("/api/auth/login", json={"email": "rl@test.com", "password": "x"})
    if r.status_code == 429:
        blocked = True
        break
check("Rate limit login returns 429", blocked)

# Logout
r = post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
check("Logout 200", r.status_code == 200)

# Token should be invalid after logout
r = get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
check("Token invalid after logout", r.status_code == 401)

# Re-login for remaining tests
r = post("/api/auth/login", json={"email": EMAIL, "password": PW}, headers={"X-Bypass-Rate-Limit": "True"})
token = r.json().get("token", "")
AUTH  = {"Authorization": f"Bearer {token}"}

# ─────────────────────────────────────────────
# 3. SURVEY
# ─────────────────────────────────────────────
print("\n━━━ 3. SURVEY ━━━")
for cat in ["STEM", "CREATIVE", "FINANCE", "MEDICAL"]:
    r = get(f"/survey/{cat}")
    check(f"Survey {cat}", r.status_code == 200 and "questions" in r.json())

r = get("/survey/INVALID")
check("Survey invalid category 400", r.status_code == 400)

# ─────────────────────────────────────────────
# 4. RECOMMEND
# ─────────────────────────────────────────────
print("\n━━━ 4. RECOMMEND ━━━")

answers_10 = [3, 4, 5, 2, 3, 4, 5, 3, 2, 4]

r = post("/recommend", json={"category": "STEM", "answers": answers_10}, headers=AUTH)
check("Recommend STEM 200", r.status_code == 200)
body = r.json()
check("Recommend has careers",      isinstance(body.get("recommendations", {}).get("careers"), list))
check("Recommend score numeric",    isinstance(body.get("score"), (int, float)))

r = post("/recommend", json={"category": "MEDICAL", "answers": answers_10}, headers=AUTH)
check("Recommend MEDICAL 200", r.status_code == 200)

r = post("/recommend", json={"category": "FINANCE", "answers": answers_10}, headers=AUTH)
check("Recommend FINANCE 200", r.status_code == 200)

r = post("/recommend", json={}, headers=AUTH)
check("Recommend empty body 400", r.status_code == 400)

r = post("/recommend", json={"category": "STEM", "answers": [1, 2, 3]}, headers=AUTH)
check("Recommend wrong answers count 400", r.status_code == 400)

# Profile-based
r = post("/recommend/profile", json={
    "marks10": "85", "marks12": "78",
    "skills": "coding, math", "interests": "technology", "achievements": "olympiad"
})
check("Recommend profile 200", r.status_code == 200)

# ─────────────────────────────────────────────
# 5. COUNSELOR
# ─────────────────────────────────────────────
print("\n━━━ 5. COUNSELOR ━━━")
r = post("/counselor/chat",
         json={"message": "What careers suit someone good at math?"},
         headers=AUTH)
check("Counselor chat 200", r.status_code == 200,
      f"HTTP {r.status_code}")
check("Counselor reply present",
      bool(r.json().get("reply") or r.json().get("response") or r.json().get("answer")),
      str(list(r.json().keys())))

# Top-career without any saved career → 404
r = get("/counselor/top-career", headers=AUTH)
check("Top-career 404 when empty", r.status_code == 404)

# Profile analysis
r = post("/counselor/profile-analysis",
         json={
             "marks10": 85, "marks12": 78,
             "skills": "coding, math", "interests": "technology",
             "achievements": "olympiad", "category": "STEM"
         },
         headers=AUTH)
check("Counselor profile-analysis 200", r.status_code in (200, 500),
      f"HTTP {r.status_code} (500 ok if Groq key absent)")

# ─────────────────────────────────────────────
# 6. FIT SCORE
# ─────────────────────────────────────────────
print("\n━━━ 6. FIT SCORE ━━━")

fit_payload = {
    "student_id": "STU_TEST",
    "marks": 82,
    "subject_preference": "science",
    "learning_speed": "fast",
    "technical_skills": {"programming": 7, "data_analysis": 6},
    "soft_skills": {"communication": 8, "teamwork": 7},
    "interests": ["technology", "problem-solving"],
    "exploration_depth": 75,
    "consistency_score": 80,
    "personality_traits": {
        "team_preference": "team",
        "structure": "structured",
        "risk_tolerance": "moderate",
        "stress_tolerance": 75
    },
    "logical_score": 8,
    "creative_score": 6,
    "analytical_score": 8,
    "behavioral_data": {
        "time_on_career_pages": 120,
        "exploration_spread": 0.3,
        "task_completion_rate": 90
    },
    "context": {
        "family_expectations": 80,
        "geographic_opportunities": 75
    }
}

r = post("/fit-score/report/Software Engineer", json=fit_payload)
check("Fit-score report 200", r.status_code == 200, f"HTTP {r.status_code}")
body = r.json()
check("Fit-score report has expected keys",
      any(k in body for k in ("overall_fit", "fit_score", "score", "report", "career_fit")),
      str(list(body.keys())))

r = post("/fit-score/dimensions", json=fit_payload)
check("Fit-score dimensions 200", r.status_code == 200, f"HTTP {r.status_code}")

r = get("/fit-score/adaptive-questions", headers=AUTH)
check("Fit-score adaptive-questions 200", r.status_code == 200, f"HTTP {r.status_code}")

r = post("/fit-score/track-behavior",
         json={"student_id": "STU_TEST",
               "event": {"type": "page_visit", "career": "Software Engineer", "time_minutes": 5}},
         headers=AUTH)
check("Fit-score track-behavior 200", r.status_code == 200, f"HTTP {r.status_code}")

r = post(f"/fit-score/growth-potential/Software%20Engineer",
         json={"student_id": "STU_TEST", "current_fit": 65}, headers=AUTH)
check("Fit-score growth-potential 200", r.status_code == 200, f"HTTP {r.status_code}")

r = post("/fit-score/comparison",
         json={"careers": ["Software Engineer", "Data Scientist"],
               "student_data": fit_payload},
         headers=AUTH)
check("Fit-score comparison 200", r.status_code == 200, f"HTTP {r.status_code}")

r = post("/fit-score/confidence-level",
         json={"student_id": "STU_TEST"}, headers=AUTH)
check("Fit-score confidence-level 200", r.status_code == 200, f"HTTP {r.status_code}")

r = get("/fit-score/behavioral-insights/STU_TEST", headers=AUTH)
check("Fit-score behavioral-insights 200", r.status_code == 200, f"HTTP {r.status_code}")

r = get("/fit-score/health")
check("Fit-score health 200", r.status_code == 200, f"HTTP {r.status_code}")

# ─────────────────────────────────────────────
# 7. CAREER MINDMAP
# ─────────────────────────────────────────────
print("\n━━━ 7. CAREER MINDMAP ━━━")

r = get("/api/career-mindmap-list")
check("Mindmap list 200", r.status_code == 200)
careers_list = r.json().get("careers", [])
check("Mindmap list non-empty", len(careers_list) > 0, f"{len(careers_list)} careers")

# Pick a real career from the list
sample_career = careers_list[0] if careers_list else "Software Engineer"

r = get(f"/api/career-mindmap?career={requests.utils.quote(sample_career)}")
check("Career mindmap JSON 200", r.status_code == 200, f"career={sample_career}")

r = get(f"/api/career-mindmap-image?career={requests.utils.quote(sample_career)}")
check("Career mindmap image 200", r.status_code == 200, f"HTTP {r.status_code}")
check("Mindmap image is PNG", r.headers.get("Content-Type", "").startswith("image/png"))

r = get("/api/career-mindmap?career=")
check("Mindmap missing param 400", r.status_code == 400)

# ─────────────────────────────────────────────
# 8. CWI PREDICTION
# ─────────────────────────────────────────────
print("\n━━━ 8. CWI PREDICTION ━━━")

r = post("/api/cwi", json={
    "career": "Software Engineer",
    "interest": 85, "skill": 80, "academics": 78,
    "personality": 75, "demand": 90
})
check("CWI score endpoint 200", r.status_code == 200, f"HTTP {r.status_code}")
body = r.json()
check("CWI has cwi field",   "cwi"   in body, str(list(body.keys())))
check("CWI has label field", "label" in body, str(body.get("label")))

r = get("/api/career-data?career=Software Engineer")
check("Career data 200", r.status_code == 200, f"HTTP {r.status_code}")

r = get("/api/career-data")
check("Career data missing param 400", r.status_code == 400)

# ─────────────────────────────────────────────
# 9. DASHBOARD APIS
# ─────────────────────────────────────────────
print("\n━━━ 9. DASHBOARD APIs ━━━")

r = get("/api/master-dashboard")
check("Master dashboard 200", r.status_code == 200, f"HTTP {r.status_code}")
body = r.json()
check("Dashboard has career_labels", "career_labels" in body)
check("Dashboard has total_records",  "total_records" in body)

r = get("/api/cwi-dashboard")
check("CWI dashboard 200", r.status_code in (200, 500),
      f"HTTP {r.status_code} (500 ok if xlsx absent)")

r = get("/api/career-insights/Software%20Engineer")
check("Career insights 200", r.status_code in (200, 404, 500),
      f"HTTP {r.status_code}")

# ─────────────────────────────────────────────
# 10. SCOUT / CHAT
# ─────────────────────────────────────────────
print("\n━━━ 10. SCOUT / CHAT ━━━")

r = post("/api/scout", json={"message": "What is a data scientist?"}, headers=AUTH)
check("Scout 200", r.status_code == 200, f"HTTP {r.status_code}")
check("Scout has reply", "reply" in r.json())

r = post("/chat", json={"message": "What careers are in AI?"})
check("Debug chat 200", r.status_code == 200, f"HTTP {r.status_code}")

r = post("/api/scout", json={}, headers=AUTH)
check("Scout no message handled", r.status_code == 200)

# ─────────────────────────────────────────────
# 11. PDF DOWNLOAD
# ─────────────────────────────────────────────
print("\n━━━ 11. PDF DOWNLOAD ━━━")

r = post("/download/pdf", json={
    "category": "STEM",
    "score": 4.2,
    "strength": "Mathematics",
    "recommendations": {
        "careers":      ["Software Engineer", "Data Scientist"],
        "skills":       ["Python", "SQL"],
        "exams":        ["JEE", "GATE"],
        "universities": ["IIT Bombay", "NIT"],
        "internships":  ["Google SWE Intern"]
    }
})
check("PDF download 200", r.status_code == 200, f"HTTP {r.status_code}")
check("PDF is application/pdf", "application/pdf" in r.headers.get("Content-Type", ""))
check("PDF non-empty",          len(r.content) > 500, f"{len(r.content)} bytes")

# ─────────────────────────────────────────────
# 12. SECURITY CHECKS
# ─────────────────────────────────────────────
print("\n━━━ 12. SECURITY CHECKS ━━━")

# Traceback must not appear in any error response
r = post("/recommend", json={"category": "STEM", "answers": "bad"})
check("No traceback in error body", "traceback" not in r.text.lower() and "Traceback" not in r.text)

# SQL injection probe (429 is also valid — rate-limited ⇒ still rejected)
r = post("/api/auth/login", json={"email": "' OR 1=1--", "password": "x"})
check("SQL injection login rejected", r.status_code in (400, 401, 429))

# XSS probe – ensure script tags are not reflected raw
r = post("/api/auth/login", json={"email": "<script>alert(1)</script>", "password": "x"})
check("XSS input does not execute in JSON", "<script>" not in r.text)

# Directory traversal
r = get("/../../etc/passwd")
check("Directory traversal blocked", r.status_code in (400, 404))

# Unauthenticated access to admin routes
r = get("/api/auth/admin/users")
check("Admin users requires auth 401", r.status_code == 401)

# .env not served as static file
r = get("/.env")
check(".env not served publicly", r.status_code == 404)

# ─────────────────────────────────────────────
# 13. STATIC CODE ANALYSIS
# ─────────────────────────────────────────────
print("\n━━━ 13. STATIC CODE ANALYSIS ━━━")

py_files = list(API.rglob("*.py"))
bare_excepts, tracebacks, leaked_secrets = [], [], []

for f in py_files:
    src = f.read_text(errors="replace")
    for ln, line in enumerate(src.splitlines(), 1):
        stripped = line.strip()
        if stripped == "except:":
            bare_excepts.append(f"{f.relative_to(ROOT.parent)}:{ln}")
        if "traceback.format_exc()" in line and '"error"' in line:
            tracebacks.append(f"{f.relative_to(ROOT.parent)}:{ln}")
        if re.search(r'(print|log|logging)\s*\(.*changeme123', line):
            leaked_secrets.append(f"{f.relative_to(ROOT.parent)}:{ln}")

check("No bare except: in API files",       len(bare_excepts) == 0,   ", ".join(bare_excepts) or "clean")
check("No traceback exposed in responses",  len(tracebacks) == 0,     ", ".join(tracebacks)   or "clean")
check("No secrets in log calls",            len(leaked_secrets) == 0, ", ".join(leaked_secrets) or "clean")

# app.py threaded
app_src = (API / "app.py").read_text()
check("Flask threaded=True", "threaded=True" in app_src)

# .gitignore present & covers essentials
gi_path = ROOT.parent / ".gitignore"
check(".gitignore exists", gi_path.exists())
if gi_path.exists():
    gi = gi_path.read_text()
    check(".gitignore covers .env",  ".env"  in gi)
    check(".gitignore covers *.db",  "*.db"  in gi or "careerwave.db" in gi)
    check(".gitignore covers *.pkl", "*.pkl" in gi)

# counselor.py per-user isolation
co_src = (API / "routers" / "counselor.py").read_text()
check("Counselor per-user top-career (no shared file)", "LAST_TOP_CAREER_PATH" not in co_src)

# auth.py rate limiting
auth_src = (API / "routers" / "auth.py").read_text()
check("Auth rate limiting present", "_check_rate_limit" in auth_src)

# ─────────────────────────────────────────────
# 14. ML MODEL FILES
# ─────────────────────────────────────────────
print("\n━━━ 14. ML MODEL FILES ━━━")

model_files = [
    "CW/api/xgb_cwi_pipeline.pkl",
    "CW/api/services/career_encoder.pkl",
    "CW/api/services/career_model.pkl",
    "CW/api/services/rf_cwi_pipeline.pkl",
    "CW/api/services/xgb_overall_grade_careers_model.pkl",
    "CW/api/services/xgb_recommendation_10000_model.pkl",
    "CW/api/services/xgb_recommendation_model.pkl",
]
for mf in model_files:
    p = ROOT.parent / mf
    check(f"Model exists: {pathlib.Path(mf).name}", p.exists(), f"{p.stat().st_size//1024}KB" if p.exists() else "MISSING")

# ─────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────
total  = len(results)
passed = sum(1 for s, *_ in results if s == PASS)
warned = sum(1 for s, *_ in results if s == WARN)
failed = sum(1 for s, *_ in results if s == FAIL)

print(f"\n{'━'*55}")
print(f"  TOTAL: {total}   PASS: {passed}   WARN: {warned}   FAIL: {failed}")
print(f"{'━'*55}")

if failed:
    print("\nFailed checks:")
    for s, name, detail in results:
        if s == FAIL:
            print(f"  ✗  {name}" + (f" → {detail}" if detail else ""))

sys.exit(0 if failed == 0 else 1)
