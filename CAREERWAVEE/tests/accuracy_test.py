"""
CareerWave Recommender — Full Accuracy Test Suite
Tests: cluster detection, tier routing, career relevance, edge cases, coverage
"""
import sys
sys.path.insert(0, '/Users/apple/Desktop/CAREERWAVEE/CW/api')
from services.recommender import generate_recommendations

PASS = "✅ PASS"
FAIL = "❌ FAIL"

results = []

def check(label, category, score_data, expected_in_top3, section=""):
    r = generate_recommendations(category, score_data)
    careers = r['careers']
    ok = any(e in careers for e in (expected_in_top3 if isinstance(expected_in_top3, list) else [expected_in_top3]))
    results.append((section, label, ok, careers))
    return ok

# ─────────────────────────────────────────────────────────────
# SECTION 1: STEM — all 9 clusters × 3 tiers = 27 tests
# ─────────────────────────────────────────────────────────────
S = "STEM"

# cluster booster helpers: return 14-item answer list
def stem(boosts: dict, base=3):
    a = [base] * 14
    for idx, val in boosts.items():
        a[idx] = val
    return a

for score, tier in [(4.8, "HIGH"), (3.0, "MID"), (1.5, "LOW")]:
    check(f"STEM {tier} ai_ml",      S, {"score": score, "answers": stem({0:5,10:5})},  ["AI Engineer","Data Scientist"],     "STEM-CLUSTER")
    check(f"STEM {tier} architecture",S, {"score": score, "answers": stem({9:5,6:5})},   ["Architect","Engineer"],             "STEM-CLUSTER")
    check(f"STEM {tier} coding",      S, {"score": score, "answers": stem({5:5,3:5})},   ["Data Scientist","IT Professional"], "STEM-CLUSTER")
    check(f"STEM {tier} engineering", S, {"score": score, "answers": stem({6:5,1:5})},   ["Engineer","AI Engineer"],          "STEM-CLUSTER")
    check(f"STEM {tier} science",     S, {"score": score, "answers": stem({2:5,7:5})},   ["Biotechnologist","Research Assistant"], "STEM-CLUSTER")
    check(f"STEM {tier} math",        S, {"score": score, "answers": stem({8:5,0:5})},   ["Data Scientist","Research Assistant"], "STEM-CLUSTER")
    check(f"STEM {tier} cyber",       S, {"score": score, "answers": stem({12:5,5:5})},  ["IT Professional","IT Support"],    "STEM-CLUSTER")
    check(f"STEM {tier} biotech",     S, {"score": score, "answers": stem({13:5,1:5,2:5})},[" Biotechnologist","Lab Technician"],"STEM-CLUSTER")
    check(f"STEM {tier} default",     S, {"score": score, "answers": [3]*14},            ["Data Scientist","Engineer","IT Professional","IT Support","Lab Technician","Technical Assistant","Research Assistant","AI Engineer","Architect","Biotechnologist"], "STEM-CLUSTER")

# ─────────────────────────────────────────────────────────────
# SECTION 2: CREATIVE — 9 clusters × 3 tiers = 27 tests
# ─────────────────────────────────────────────────────────────
C = "CREATIVE"

def creative(boosts: dict, base=3):
    a = [base] * 14
    for idx, val in boosts.items():
        a[idx] = val
    return a

for score, tier in [(4.8, "HIGH"), (3.0, "MID"), (1.5, "LOW")]:
    check(f"CREATIVE {tier} acting",       C, {"score": score, "answers": creative({0:5,10:5})},  ["Actor / Performer","Filmmaker"],         "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} fashion_design",C, {"score": score, "answers": creative({11:5,3:5})}, ["Fashion Designer","Interior Designer"],  "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} music",        C, {"score": score, "answers": creative({1:5,8:5})},   ["Musician","Artist"],                     "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} writing",      C, {"score": score, "answers": creative({5:5,1:5})},   ["Journalist","Content Creator"],          "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} digital",      C, {"score": score, "answers": creative({6:5,3:5})},   ["Content Creator","Filmmaker","Graphic Designer","Animator"], "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} visual",       C, {"score": score, "answers": creative({0:5,3:5,2:5})},["Artist","Lead Designer","Illustrator"],  "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} collab",       C, {"score": score, "answers": creative({7:5,4:5})},   ["Filmmaker","Creative Director","Actor / Performer","Illustrator"], "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} dance",        C, {"score": score, "answers": creative({12:5,4:5,8:5})},["Actor / Performer","Artist","Illustrator"], "CREATIVE-CLUSTER")
    check(f"CREATIVE {tier} brand_design", C, {"score": score, "answers": creative({13:5,3:5,9:5})},["Lead Designer","Graphic Designer","Junior Designer"], "CREATIVE-CLUSTER")

# ─────────────────────────────────────────────────────────────
# SECTION 3: FINANCE — 9 clusters × 3 tiers = 27 tests
# ─────────────────────────────────────────────────────────────
F = "FINANCE"

def finance(boosts: dict, base=3):
    a = [base] * 14
    for idx, val in boosts.items():
        a[idx] = val
    return a

for score, tier in [(4.8, "HIGH"), (3.0, "MID"), (1.5, "LOW")]:
    check(f"FINANCE {tier} analyst",     F, {"score": score, "answers": finance({10:5,4:5})},  ["Financial Analyst","Investment Banker","Chartered Accountant","Business Analyst"], "FINANCE-CLUSTER")
    check(f"FINANCE {tier} compliance",  F, {"score": score, "answers": finance({11:5,8:5})},  ["Tax Consultant","Auditor","Accountant","Insurance Professional"],                  "FINANCE-CLUSTER")
    check(f"FINANCE {tier} accounting",  F, {"score": score, "answers": finance({0:5,1:5})},   ["Chartered Accountant","Accountant","Accounts Assistant"],                         "FINANCE-CLUSTER")
    check(f"FINANCE {tier} markets",     F, {"score": score, "answers": finance({2:5,5:5})},   ["Economist","Investment Banker","Banker"],                                         "FINANCE-CLUSTER")
    check(f"FINANCE {tier} investment",  F, {"score": score, "answers": finance({3:5,4:5})},   ["Financial Analyst","Investment Banker","Business Analyst","Accounts Assistant"],   "FINANCE-CLUSTER")
    check(f"FINANCE {tier} enterprise",  F, {"score": score, "answers": finance({6:5,7:5})},   ["Entrepreneur","Business Analyst","Banker","Clerk"],                               "FINANCE-CLUSTER")
    check(f"FINANCE {tier} risk",        F, {"score": score, "answers": finance({8:5,1:5})},   ["Investment Banker","Auditor","Insurance Professional","Accounts Assistant"],       "FINANCE-CLUSTER")
    check(f"FINANCE {tier} banking_adv", F, {"score": score, "answers": finance({12:5,2:5,5:5})},["Banker","Financial Analyst","Teller","Accountant"],                             "FINANCE-CLUSTER")
    check(f"FINANCE {tier} economics",   F, {"score": score, "answers": finance({13:5,2:5,4:5})},["Economist","Financial Analyst","Business Analyst","Clerk"],                    "FINANCE-CLUSTER")

# ─────────────────────────────────────────────────────────────
# SECTION 4: MEDICAL — 9 clusters × 3 tiers = 27 tests
# ─────────────────────────────────────────────────────────────
M = "MEDICAL"

def medical(boosts: dict, base=3):
    a = [base] * 14
    for idx, val in boosts.items():
        a[idx] = val
    return a

for score, tier in [(4.8, "HIGH"), (3.0, "MID"), (1.5, "LOW")]:
    check(f"MEDICAL {tier} surgery",      M, {"score": score, "answers": medical({10:5,0:5,6:5})}, ["Surgeon","Doctor"],                          "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} emergency",    M, {"score": score, "answers": medical({11:5,2:5,4:5})}, ["Doctor","Paramedic","Nurse"],                 "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} clinical",     M, {"score": score, "answers": medical({0:5,6:5})},      ["Doctor","Surgeon","Physiotherapist","Nurse"], "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} research",     M, {"score": score, "answers": medical({1:5,8:5})},      ["Medical Researcher","Biotechnologist","Lab Technician"], "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} pharmacy",     M, {"score": score, "answers": medical({3:5,1:5})},      ["Pharmacist","Biotechnologist","Lab Technician"], "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} care",         M, {"score": score, "answers": medical({2:5,7:5,4:5})},  ["Doctor","Physiotherapist","Nurse","Paramedic"], "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} disease",      M, {"score": score, "answers": medical({5:5,0:5})},      ["Surgeon","Doctor","Pharmacist","Lab Technician"], "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} physio",       M, {"score": score, "answers": medical({12:5,2:5,7:5})}, ["Physiotherapist","Nurse","Paramedic"],        "MEDICAL-CLUSTER")
    check(f"MEDICAL {tier} mental_health",M, {"score": score, "answers": medical({13:5,7:5,4:5})}, ["Doctor","Nurse","Physiotherapist"],           "MEDICAL-CLUSTER")

# ─────────────────────────────────────────────────────────────
# SECTION 5: TIER BOUNDARY ACCURACY
# ─────────────────────────────────────────────────────────────
def assert_tier(label, category, score, boost_idx, high_career, low_career):
    a = [3]*14; a[boost_idx] = 5
    rh = generate_recommendations(category, {"score": 4.5, "answers": a})['careers']
    rm = generate_recommendations(category, {"score": 2.5, "answers": a})['careers']
    rl = generate_recommendations(category, {"score": 1.0, "answers": a})['careers']
    ok_high = high_career in rh
    ok_mid  = any(c not in [low_career] for c in rm)  # mid returns something sensible
    ok_low  = low_career in rl
    results.append(("TIER-BOUNDARY", f"{label} high→{high_career}", ok_high, rh))
    results.append(("TIER-BOUNDARY", f"{label} mid sensible",        ok_mid,  rm))
    results.append(("TIER-BOUNDARY", f"{label} low→{low_career}",    ok_low,  rl))

assert_tier("STEM",     S, 4.5, 5,  "Data Scientist",   "IT Support")
assert_tier("CREATIVE", C, 4.5, 5,  "Journalist",       "Junior Designer")
assert_tier("FINANCE",  F, 4.5, 0,  "Chartered Accountant","Clerk")
assert_tier("MEDICAL",  M, 4.5, 0,  "Doctor",           "Nurse")

# ─────────────────────────────────────────────────────────────
# SECTION 6: EDGE CASES
# ─────────────────────────────────────────────────────────────
def edge(label, category, score_data):
    try:
        r = generate_recommendations(category, score_data)
        ok = bool(r.get('careers')) and len(r['careers']) > 0
        results.append(("EDGE-CASE", label, ok, r.get('careers', [])))
    except Exception as e:
        results.append(("EDGE-CASE", label, False, [f"EXCEPTION: {e}"]))

edge("STEM  all-5s",   S, {"score": 5.0, "answers": [5]*14})
edge("STEM  all-1s",   S, {"score": 1.0, "answers": [1]*14})
edge("STEM  all-3s",   S, {"score": 3.0, "answers": [3]*14})
edge("STEM  score=0",  S, {"score": 0.0, "answers": [3]*14})
edge("STEM  score=None", S, {"score": None, "answers": [3]*14})
edge("STEM  score=str",  S, {"score": "bad", "answers": [3]*14})
edge("STEM  10 answers", S, {"score": 3.0, "answers": [3]*10})
edge("STEM  14 answers", S, {"score": 3.0, "answers": [3]*14})
edge("CREATIVE all-5s", C, {"score": 5.0, "answers": [5]*14})
edge("CREATIVE all-1s", C, {"score": 1.0, "answers": [1]*14})
edge("FINANCE  all-5s", F, {"score": 5.0, "answers": [5]*14})
edge("FINANCE  all-1s", F, {"score": 1.0, "answers": [1]*14})
edge("MEDICAL  all-5s", M, {"score": 5.0, "answers": [5]*14})
edge("MEDICAL  all-1s", M, {"score": 1.0, "answers": [1]*14})

# ─────────────────────────────────────────────────────────────
# SECTION 7: CAREER COVERAGE — every unique career reachable
# ─────────────────────────────────────────────────────────────
from services.recommender import CAREER_LIST
all_reachable = set()
for cat in [S, C, F, M]:
    for score in [5.0, 3.0, 1.0]:
        for boost_idx in range(14):
            a = [3]*14; a[boost_idx] = 5
            r = generate_recommendations(cat, {"score": score, "answers": a})
            all_reachable.update(r['careers'])

total_careers = len(CAREER_LIST)
reachable_count = len(all_reachable)
coverage_pct = reachable_count / total_careers * 100
results.append(("COVERAGE", f"Careers reachable: {reachable_count}/{total_careers}", coverage_pct >= 90, list(all_reachable)[:5]))

# ─────────────────────────────────────────────────────────────
# PRINT RESULTS
# ─────────────────────────────────────────────────────────────
sections = ["STEM-CLUSTER","CREATIVE-CLUSTER","FINANCE-CLUSTER","MEDICAL-CLUSTER",
            "TIER-BOUNDARY","EDGE-CASE","COVERAGE"]
section_names = {
    "STEM-CLUSTER":    "STEM Cluster Routing",
    "CREATIVE-CLUSTER":"CREATIVE Cluster Routing",
    "FINANCE-CLUSTER": "FINANCE Cluster Routing",
    "MEDICAL-CLUSTER": "MEDICAL Cluster Routing",
    "TIER-BOUNDARY":   "Tier Boundary Accuracy",
    "EDGE-CASE":       "Edge Cases",
    "COVERAGE":        "Career Coverage",
}

print("\n" + "═"*70)
print("  CareerWave Recommender — Accuracy Test Report")
print("═"*70)

grand_pass = grand_total = 0
for sec in sections:
    sec_results = [(l,ok,c) for (s,l,ok,c) in results if s == sec]
    p = sum(1 for _,ok,_ in sec_results if ok)
    t = len(sec_results)
    grand_pass += p; grand_total += t
    pct = p/t*100 if t else 0
    print(f"\n[{section_names[sec]}]  {p}/{t}  ({pct:.0f}%)")
    for label, ok, careers in sec_results:
        status = PASS if ok else FAIL
        print(f"  {status}  {label}  →  {careers[:3] if isinstance(careers, list) else careers}")

print("\n" + "═"*70)
accuracy = grand_pass / grand_total * 100 if grand_total else 0
print(f"  OVERALL ACCURACY:  {grand_pass}/{grand_total}  =  {accuracy:.1f}%")
if accuracy == 100.0:
    print("  🎯 Perfect score — all checks passed!")
elif accuracy >= 90:
    print("  ✅ Excellent accuracy")
elif accuracy >= 75:
    print("  ⚠️  Some issues detected — review FAILs above")
else:
    print("  ❌ Significant issues — review FAILs above")
print("═"*70 + "\n")

print(f"Career coverage detail: {reachable_count}/{total_careers} careers reachable ({coverage_pct:.1f}%)")
unreachable = [c for c in CAREER_LIST if c not in all_reachable]
if unreachable:
    print(f"  Unreachable: {unreachable}")
else:
    print("  All careers are reachable ✅")
print()
