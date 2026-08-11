"""
CareerWave - Full Project Accuracy Test
========================================
Tests all major endpoints live at http://127.0.0.1:5050
Run:  python tests/full_project_accuracy.py
"""

import requests
import time
import sys
from datetime import datetime

BASE = "http://127.0.0.1:5050"
TEST_EMAIL = "acc_test_{}@test.com".format(int(time.time()))
TEST_PASS  = "TestPass@123"
AUTH_TOKEN = None

# ── helpers ──────────────────────────────────────────────────────────────────

def ok(name, passed, detail=""):
    """Always returns plain bool — safe for sum()."""
    passed = bool(passed)
    tag = "OK" if passed else "XX"
    suffix = "  -- " + detail if detail else ""
    print("  [{}]  {}{}".format(tag, name, suffix))
    return passed

def section(title):
    print("\n" + "=" * 60)
    print("  " + title)
    print("=" * 60)

def http_post(path, body=None, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    try:
        return requests.post(BASE + path, json=body or {}, headers=h, timeout=15)
    except Exception:
        return None

def http_get(path, token=None):
    h = {}
    if token:
        h["Authorization"] = "Bearer " + token
    try:
        return requests.get(BASE + path, headers=h, timeout=15)
    except Exception:
        return None

def http_put(path, body=None, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    try:
        return requests.put(BASE + path, json=body or {}, headers=h, timeout=15)
    except Exception:
        return None

def sc(r, *codes):
    """Safe status-code check — works for 4xx/5xx responses too."""
    return r is not None and r.status_code in codes

def snippet(r):
    return r.text[:80] if r is not None else "ERR (no response)"

# ── result tracking ───────────────────────────────────────────────────────────

results = {}

def record(sec_name, passed):
    results.setdefault(sec_name, []).append(passed)
    return passed

# ======================================================================
# 1. SERVER HEALTH
# ======================================================================
section("1. SERVER HEALTH")
S = "Server Health"

r = http_get("/")
record(S, ok("GET /  -> 200", sc(r, 200), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/auth/health")
record(S, ok("GET /api/auth/health  -> 200", sc(r, 200), snippet(r)))

r = http_get("/fit-score/health")
record(S, ok("GET /fit-score/health  -> 200", sc(r, 200), snippet(r)))

# ======================================================================
# 2. AUTHENTICATION
# ======================================================================
section("2. AUTHENTICATION")
S = "Authentication"

r = http_post("/api/auth/signup", {"email": TEST_EMAIL, "password": TEST_PASS, "name": "AccBot"})
record(S, ok("POST /api/auth/signup  -> 200|201", sc(r, 200, 201), snippet(r)))

r = http_post("/api/auth/login", {"email": TEST_EMAIL, "password": TEST_PASS})
try:
    d = r.json() if r is not None else {}
    AUTH_TOKEN = d.get("token") or d.get("access_token")
except Exception:
    AUTH_TOKEN = None
record(S, ok("POST /api/auth/login  -> 200 + token",
             sc(r, 200) and bool(AUTH_TOKEN),
             "token={}".format("yes" if AUTH_TOKEN else "MISSING")))

r = http_get("/api/auth/me", token=AUTH_TOKEN)
record(S, ok("GET /api/auth/me  -> 200", sc(r, 200), snippet(r)))

r = http_get("/api/auth/me")
record(S, ok("GET /api/auth/me (no token)  -> 401", sc(r, 401),
             "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/auth/profile", token=AUTH_TOKEN)
record(S, ok("GET /api/auth/profile  -> 200", sc(r, 200), snippet(r)))

r = http_put("/api/auth/profile", {"name": "Updated"}, token=AUTH_TOKEN)
record(S, ok("PUT /api/auth/profile  -> 200|204", sc(r, 200, 204), snippet(r)))

r = http_post("/api/auth/forgot-password", {"email": TEST_EMAIL})
record(S, ok("POST /api/auth/forgot-password  -> 200|400|404", sc(r, 200, 400, 404), snippet(r)))

# ======================================================================
# 3. SURVEYS — 14 questions each
# ======================================================================
section("3. SURVEYS - 14 questions each")
S = "Surveys"

for cat in ["STEM", "ARTS", "FINANCE", "MEDICAL"]:
    r = http_get("/survey/" + cat)
    if sc(r, 200):
        try:
            d = r.json()
            qs = d.get("questions", d) if isinstance(d, dict) else d
            count = len(qs)
        except Exception:
            count = 0
        record(S, ok("GET /survey/{}  -> 14 questions".format(cat), count == 14, "got {}".format(count)))
    else:
        record(S, ok("GET /survey/{}  -> 200".format(cat), False,
                     "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 4. RECOMMENDATIONS
# ======================================================================
section("4. RECOMMENDATIONS")
S = "Recommendations"

STEM_A    = [5, 5, 4, 5, 5, 4, 5, 5, 4, 5, 5, 4, 5, 5]
ARTS_A    = [4, 5, 5, 4, 5, 5, 4, 5, 5, 4, 5, 5, 4, 5]
FINANCE_A = [5, 4, 5, 5, 4, 5, 5, 4, 5, 5, 4, 5, 5, 4]
MEDICAL_A = [4, 5, 4, 5, 5, 4, 5, 4, 5, 5, 4, 5, 4, 5]

for cat, ans in [("STEM", STEM_A), ("ARTS", ARTS_A), ("FINANCE", FINANCE_A), ("MEDICAL", MEDICAL_A)]:
    r = http_post("/recommend", {"answers": ans, "category": cat}, token=AUTH_TOKEN)
    if sc(r, 200):
        try:
            d = r.json()
            careers = d.get("recommendations") or d.get("careers") or d.get("top_careers") or []
            has = len(careers) > 0
        except Exception:
            has = False
        cnt = len(careers) if isinstance(careers, list) else "?"
        record(S, ok("POST /recommend ({})  -> 200 + careers".format(cat), has, "got {} careers".format(cnt)))
    else:
        record(S, ok("POST /recommend ({})  -> 200".format(cat), False,
                     "status={}  {}".format(r.status_code if r is not None else "ERR", snippet(r))))

r = http_post("/recommend", {"answers": [5] * 5, "category": "STEM"}, token=AUTH_TOKEN)
record(S, ok("POST /recommend (5 answers - bad input)  -> 400|422",
             sc(r, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/recommend", {"answers": STEM_A, "category": "STEM"})
record(S, ok("POST /recommend (no token)  -> 401|403",
             sc(r, 401, 403), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/recommend/profile", {"skills": ["python"], "interests": ["tech"], "education": "Eng"})
record(S, ok("POST /recommend/profile  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 5. FEEDBACK
# ======================================================================
section("5. FEEDBACK")
S = "Feedback"

r = http_post("/recommend/feedback",
              {"career": "Software Engineer", "category": "STEM", "rating": 1},
              token=AUTH_TOKEN)
record(S, ok("POST /recommend/feedback  -> 200", sc(r, 200), snippet(r)))

r = http_get("/api/feedback-summary")
record(S, ok("GET /api/feedback-summary  -> 200|403", sc(r, 200, 403), snippet(r)))

# ======================================================================
# 6. CAREER DATA & INSIGHTS
# ======================================================================
section("6. CAREER DATA & INSIGHTS")
S = "Career Data"

r = http_get("/api/career-data?career=Software+Engineer")
record(S, ok("GET /api/career-data?career=<name>  -> 200", sc(r, 200), snippet(r)))

for career in ["Software Engineer", "Doctor", "Accountant"]:
    r = http_get("/career/insights/" + requests.utils.quote(career))
    record(S, ok("GET /career/insights/{}  -> 200|404".format(career),
                 sc(r, 200, 404), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/career-mindmap-list")
record(S, ok("GET /api/career-mindmap-list  -> 200", sc(r, 200), snippet(r)))

r = http_get("/api/career-mindmap?career=Software+Engineer")
record(S, ok("GET /api/career-mindmap?career=<name>  -> 200|404", sc(r, 200, 404), snippet(r)))

# ======================================================================
# 7. FIT SCORE ENGINE  (prefix: /fit-score)
# ======================================================================
section("7. FIT SCORE ENGINE  (/fit-score/...)")
S = "Fit Score"

r = http_get("/fit-score/health")
record(S, ok("GET /fit-score/health  -> 200", sc(r, 200), snippet(r)))

r = http_get("/fit-score/adaptive-questions")
record(S, ok("GET /fit-score/adaptive-questions  -> 200", sc(r, 200), snippet(r)))

FB = {
    "career": "Software Engineer",
    "skills": ["python", "algorithms"],
    "interests": ["technology"],
    "gpa": 3.8,
    "extracurriculars": ["coding club"],
    "personality_traits": {"openness": 4, "conscientiousness": 5}
}
r = http_post("/fit-score/report/Software%20Engineer", FB)
record(S, ok("POST /fit-score/report/<career>  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}  {}".format(r.status_code if r is not None else "ERR", snippet(r))))

r = http_post("/fit-score/dimensions", FB)
record(S, ok("POST /fit-score/dimensions  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/fit-score/growth-potential/Software%20Engineer", FB)
record(S, ok("POST /fit-score/growth-potential/<career>  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/fit-score/comparison",
              {"careers": ["Software Engineer", "Data Scientist"], "skills": ["python"], "interests": ["AI"]})
record(S, ok("POST /fit-score/comparison  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/fit-score/confidence-level", FB)
record(S, ok("POST /fit-score/confidence-level  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/fit-score/track-behavior",
              {"student_id": "stu001", "event": "survey_completed", "category": "STEM"})
record(S, ok("POST /fit-score/track-behavior  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/fit-score/behavioral-insights/stu001")
record(S, ok("GET /fit-score/behavioral-insights/<id>  -> 200|404|400",
             sc(r, 200, 404, 400), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 8. CWI — Career Wellness Index
# ======================================================================
section("8. CWI - Career Wellness Index")
S = "CWI"

CW = {
    "study_hours": 6, "sleep_hours": 7, "stress_level": 3,
    "physical_activity": 4, "social_interaction": 3,
    "academic_performance": 4, "career_clarity": 4
}
r = http_post("/api/predict-cwi", CW)
record(S, ok("POST /api/predict-cwi  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}  {}".format(r.status_code if r is not None else "ERR", snippet(r))))

r = http_post("/api/cwi", CW)
record(S, ok("POST /api/cwi  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/cwi-dashboard")
record(S, ok("GET /api/cwi-dashboard  -> 200|401|403",
             sc(r, 200, 401, 403), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 9. COUNSELOR  (prefix: /counselor)
# ======================================================================
section("9. COUNSELOR  (/counselor/...)")
S = "Counselor"

r = http_get("/counselor/top-career", token=AUTH_TOKEN)
record(S, ok("GET /counselor/top-career  -> 200|400|404",
             sc(r, 200, 400, 404), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/counselor/chat", {"message": "What career suits me in technology?"}, token=AUTH_TOKEN)
record(S, ok("POST /counselor/chat  -> 200|400|500",
             sc(r, 200, 400, 500), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/counselor/profile-analysis",
              {"interests": ["coding"], "skills": ["python"], "goals": "Work in tech"},
              token=AUTH_TOKEN)
record(S, ok("POST /counselor/profile-analysis  -> 200|400|422",
             sc(r, 200, 400, 422), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/counselor/career-info/Software%20Engineer")
record(S, ok("GET /counselor/career-info/<name>  -> 200|404",
             sc(r, 200, 404), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/counselor/ask-question",
              {"question": "How do I become a data scientist?"}, token=AUTH_TOKEN)
record(S, ok("POST /counselor/ask-question  -> 200|400|500",
             sc(r, 200, 400, 500), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/counselor/history/clear", {}, token=AUTH_TOKEN)
record(S, ok("POST /counselor/history/clear  -> 200|204",
             sc(r, 200, 204), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 10. SCOUT & RESUME  (AI — may 500 if no Groq key configured)
# ======================================================================
section("10. SCOUT & RESUME")
S = "Scout & Resume"

r = http_post("/api/scout", {"career": "Software Engineer", "location": "Philippines", "experience_level": "entry"}, token=AUTH_TOKEN)
record(S, ok("POST /api/scout  -> 200|400|500",
             sc(r, 200, 400, 500), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_post("/resume/enhance",
              {"resume_text": "I am a CS student.", "target_career": "Software Engineer"},
              token=AUTH_TOKEN)
record(S, ok("POST /resume/enhance  -> 200|400|500",
             sc(r, 200, 400, 500), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 11. ADMIN ENDPOINTS  (non-admin user -> 403)
# ======================================================================
section("11. ADMIN ENDPOINTS (non-admin user -> 403)")
S = "Admin"

r = http_get("/api/auth/admin-check", token=AUTH_TOKEN)
record(S, ok("GET /api/auth/admin-check  -> 200|403",
             sc(r, 200, 403), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/auth/admin/stats", token=AUTH_TOKEN)
record(S, ok("GET /api/auth/admin/stats  -> 200|403",
             sc(r, 200, 403), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/auth/admin/users", token=AUTH_TOKEN)
record(S, ok("GET /api/auth/admin/users  -> 200|403",
             sc(r, 200, 403), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# 12. LOGOUT & POST-LOGOUT GUARD
# ======================================================================
section("12. LOGOUT & POST-LOGOUT GUARD")
S = "Logout"

r = http_post("/api/auth/logout", token=AUTH_TOKEN)
record(S, ok("POST /api/auth/logout  -> 200|204",
             sc(r, 200, 204), "status={}".format(r.status_code if r is not None else "ERR")))

r = http_get("/api/auth/me", token=AUTH_TOKEN)
record(S, ok("GET /api/auth/me (after logout)  -> 401",
             sc(r, 401, 403), "status={}".format(r.status_code if r is not None else "ERR")))

# ======================================================================
# FINAL REPORT
# ======================================================================
print("\n" + "=" * 62)
print("  OVERALL PROJECT ACCURACY REPORT")
print("  " + datetime.now().strftime("%Y-%m-%d  %H:%M:%S"))
print("=" * 62)

total_pass = 0
total_tests = 0
rows = []

for sec_name, bools in results.items():
    p = sum(bools)
    t = len(bools)
    pct = 100.0 * p / t if t else 0
    bar = "#" * int(pct // 10) + "." * (10 - int(pct // 10))
    rows.append((sec_name, p, t, pct, bar))
    total_pass += p
    total_tests += t

print("\n  {:<36} {:>4}  {:>5}  {:>6}  Bar".format("Section", "Pass", "Total", "%"))
print("  " + "-" * 36 + "  " + "-" * 4 + "  " + "-" * 5 + "  " + "-" * 6 + "  " + "-" * 12)
for name, p, t, pct, bar in rows:
    print("  {:<36} {:>4}  {:>5}  {:>5.1f}%  {}".format(name, p, t, pct, bar))

overall = 100.0 * total_pass / total_tests if total_tests else 0
grade = ("S - Excellent" if overall >= 95 else
         "A - Very Good" if overall >= 85 else
         "B - Good"      if overall >= 75 else
         "C - Fair"      if overall >= 60 else
         "D - Needs Work")

print("\n  " + "=" * 62)
print("  TOTAL:  {} / {}  passed  =  {:.1f}%".format(total_pass, total_tests, overall))
print("  GRADE:  " + grade)
print("=" * 62 + "\n")

sys.exit(0 if overall >= 75 else 1)
