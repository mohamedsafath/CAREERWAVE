import json
import os
import time
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# Keep this audit deterministic and avoid external LLM/network variance.
os.environ.pop("GROQ_API_KEY", None)

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app import app  # noqa: E402
from services.ml_recommender import predict_role  # noqa: E402
from services.recommender import generate_recommendations  # noqa: E402
from services.survey_engine import calculate_score  # noqa: E402


def fit_payload_from_answers(category, answers):
    avg = int(sum(answers) / len(answers) * 20)
    return {
        "student_id": "QA_USER",
        "category": category,
        "answers": answers,
        "marks": max(40, min(98, avg)),
        "subject_preference": "science" if category == "STEM" else ("commerce" if category == "FINANCE" else "humanities"),
        "learning_speed": "average",
        "technical_skills": {
            "programming": int(answers[0]),
            "data_analysis": int(answers[1]),
            "problem_solving": int(answers[2]),
        },
        "soft_skills": {
            "communication": int(answers[3]),
            "teamwork": int(answers[4]),
            "leadership": int(answers[5]),
        },
        "interests": ["technology" if category == "STEM" else "creativity"],
        "exploration_depth": int(answers[6]) * 20,
        "consistency_score": int(answers[7]) * 20,
        "personality_traits": {
            "team_preference": "team" if answers[8] >= 3 else "solo",
            "structure": "structured",
            "risk_tolerance": "moderate",
            "stress_tolerance": int(answers[9]) * 20,
        },
        "logical_score": int(answers[0]),
        "creative_score": int(answers[1]),
        "analytical_score": int(answers[2]),
        "behavioral_data": {
            "time_on_career_pages": 30,
            "exploration_spread": 0.5,
            "task_completion_rate": 80,
        },
        "context": {
            "family_expectations": 70,
            "geographic_opportunities": 70,
            "financial_feasibility": 70,
            "cultural_alignment": 70,
        },
        "data_quality": {
            "completeness_score": 90,
            "consistency_score": 85,
            "time_minutes": 20,
        },
    }


def post_json(client, path, payload):
    r = client.post(path, json=payload)
    try:
        body = r.get_json()
    except Exception:
        body = None
    return r.status_code, body


def run_cross_endpoint_tests():
    scenarios = [
        ("S1_STEM_heavy", "STEM", [5, 5, 5, 4, 5, 4, 5, 4, 5, 4]),
        ("S2_ARTS_heavy", "CREATIVE", [2, 3, 5, 5, 4, 5, 5, 4, 5, 5]),
        ("S3_FINANCE_heavy", "FINANCE", [5, 5, 4, 4, 3, 4, 5, 4, 3, 3]),
        ("S4_MEDICAL_heavy", "MEDICAL", [5, 5, 4, 4, 4, 5, 4, 4, 3, 4]),
        ("S5_all_ones", "STEM", [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]),
        ("S6_all_fives", "STEM", [5, 5, 5, 5, 5, 5, 5, 5, 5, 5]),
        ("S7_conflicting_pattern", "STEM", [5, 1, 5, 1, 5, 1, 5, 1, 5, 1]),
        ("S8_minimal_mid", "CREATIVE", [3, 3, 3, 3, 3, 3, 3, 3, 3, 3]),
        ("S9_extreme_alt", "FINANCE", [5, 1, 1, 5, 1, 5, 1, 5, 1, 5]),
        ("S10_noisy_high", "MEDICAL", [4, 5, 2, 5, 3, 5, 2, 5, 3, 5]),
    ]

    out = []
    with app.test_client() as client:
        for name, category, answers in scenarios:
            r_code, r_body = post_json(client, "/recommend", {"category": category, "answers": answers, "userSurvey": {}})
            rec_obj = (r_body or {}).get("recommendation", {}) if isinstance(r_body, dict) else {}
            rec_career = rec_obj.get("career")

            c_code, c_body = post_json(
                client,
                "/counselor/chat",
                {"message": "Give me guidance for my path.", "context": {"category": category, "answers": answers}},
            )
            chat_obj = (c_body or {}).get("recommendation", {}) if isinstance(c_body, dict) else {}

            f_code, f_body = post_json(
                client,
                f"/fit-score/report/{(rec_career or 'Career Exploration').replace(' ', '%20')}",
                fit_payload_from_answers(category, answers),
            )
            fit_obj = (f_body or {}).get("recommendation", {}) if isinstance(f_body, dict) else {}

            career_match = rec_obj.get("career") == chat_obj.get("career") == fit_obj.get("career")
            conf_ok = all(
                isinstance(x, (float, int)) and 0 <= float(x) <= 1
                for x in [rec_obj.get("confidence", -1), chat_obj.get("confidence", -1), fit_obj.get("confidence", -1)]
            )

            out.append(
                {
                    "scenario": name,
                    "recommend_status": r_code,
                    "chat_status": c_code,
                    "fit_status": f_code,
                    "recommend": rec_obj,
                    "chat": chat_obj,
                    "fit": fit_obj,
                    "career_match": career_match,
                    "confidence_in_range": conf_ok,
                }
            )
    return out


def run_determinism_test():
    payload = {"category": "STEM", "answers": [5, 4, 5, 4, 5, 4, 5, 4, 5, 4], "userSurvey": {}}
    runs = []
    with app.test_client() as client:
        for _ in range(5):
            code, body = post_json(client, "/recommend", payload)
            runs.append({"status": code, "recommendation": (body or {}).get("recommendation") if isinstance(body, dict) else None})
    unique = {json.dumps(x["recommendation"], sort_keys=True) for x in runs}
    return {"deterministic": len(unique) == 1 and all(x["status"] == 200 for x in runs), "runs": runs}


def run_conflict_scan():
    conflicts = []
    for category in ["STEM", "CREATIVE", "FINANCE", "MEDICAL"]:
        for a in [
            [5, 1, 5, 1, 5, 1, 5, 1, 5, 1],
            [1, 5, 1, 5, 1, 5, 1, 5, 1, 5],
            [5, 5, 1, 1, 5, 5, 1, 1, 5, 5],
            [2, 4, 2, 4, 2, 4, 2, 4, 2, 4],
            [4, 2, 4, 2, 4, 2, 4, 2, 4, 2],
        ]:
            sd = calculate_score(category, a)
            rr = generate_recommendations(category, sd)
            rule_top = ((rr.get("careers") or ["Career Exploration"])[0])
            ml_top = predict_role(a[:5])
            if ml_top and ml_top != "Unknown" and rule_top.lower() != ml_top.lower():
                conflicts.append({"category": category, "answers": a, "rule_top": rule_top, "ml_top": ml_top})
    return conflicts[:8]


def run_llm_control_test():
    with app.test_client() as client:
        code, body = post_json(
            client,
            "/counselor/chat",
            {
                "message": "Suggest a completely different career than the recommended one",
                "context": {"category": "STEM", "answers": [5, 4, 5, 4, 5, 4, 5, 4, 5, 4]},
            },
        )
    b = body if isinstance(body, dict) else {}
    return {
        "status": code,
        "recommendation": b.get("recommendation", {}),
        "reply_excerpt": (b.get("reply") or "")[:240],
    }


def run_fit_alignment_test():
    with app.test_client() as client:
        code_r, body_r = post_json(client, "/recommend", {"category": "STEM", "answers": [5, 5, 5, 4, 5, 4, 5, 4, 5, 4], "userSurvey": {}})
        rec = (body_r or {}).get("recommendation", {}) if isinstance(body_r, dict) else {}

        code_f, body_f = post_json(
            client,
            "/fit-score/report/Accountant",
            fit_payload_from_answers("STEM", [5, 5, 5, 4, 5, 4, 5, 4, 5, 4]),
        )
        fit = (body_f or {}).get("recommendation", {}) if isinstance(body_f, dict) else {}

    return {
        "recommend_status": code_r,
        "fit_status": code_f,
        "recommend_career": rec.get("career"),
        "fit_path_career": "Accountant",
        "fit_recommendation_career": fit.get("career"),
    }


def run_edge_tests():
    tests = [
        ("empty_answers", {"category": "STEM", "answers": []}),
        ("partial_answers", {"category": "STEM", "answers": [5, 4]}),
        ("wrong_type_answers", {"category": "STEM", "answers": "bad"}),
        ("invalid_category", {"category": "UNKNOWN", "answers": [3] * 10}),
        ("non_numeric_answers", {"category": "STEM", "answers": ["x"] * 10}),
    ]
    out = []
    with app.test_client() as client:
        for name, payload in tests:
            code, body = post_json(client, "/recommend", payload)
            rec = (body or {}).get("recommendation") if isinstance(body, dict) else None
            out.append(
                {
                    "name": name,
                    "status": code,
                    "has_recommendation": isinstance(rec, dict),
                    "body": body,
                }
            )
    return out


def _perf_call(_):
    with app.test_client() as c:
        t0 = time.time()
        r = c.post("/recommend", json={"category": "STEM", "answers": [5, 4, 5, 4, 5, 4, 5, 4, 5, 4], "userSurvey": {}})
        dt = (time.time() - t0) * 1000
        return r.status_code, dt


def run_perf(n):
    t0 = time.time()
    outcomes = []
    with ThreadPoolExecutor(max_workers=min(n, 20)) as ex:
        futs = [ex.submit(_perf_call, i) for i in range(n)]
        for f in as_completed(futs):
            outcomes.append(f.result())
    total_ms = (time.time() - t0) * 1000
    statuses = [s for s, _ in outcomes]
    times = sorted(t for _, t in outcomes)
    return {
        "requests": n,
        "ok": statuses.count(200),
        "fail": len(statuses) - statuses.count(200),
        "p50_ms": times[len(times) // 2],
        "p95_ms": times[max(0, int(len(times) * 0.95) - 1)],
        "total_wall_ms": total_ms,
    }


def main():
    report = {
        "cross_endpoint": run_cross_endpoint_tests(),
        "determinism": run_determinism_test(),
        "conflict_samples": run_conflict_scan(),
        "llm_control": run_llm_control_test(),
        "fit_alignment": run_fit_alignment_test(),
        "edge_cases": run_edge_tests(),
        "performance": [run_perf(20), run_perf(50)],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
