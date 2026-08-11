import time
from CW.api.app import app


def run_manual_conflict_probe() -> None:
    c = app.test_client()

    email = f"manual_conflict_{int(time.time())}@example.com"
    password = "QaStrong!123"
    s = c.post('/api/auth/signup', json={"email": email, "password": password, "full_name": "Manual QA"})
    if s.status_code not in (200, 201):
        print('SIGNUP_FAIL', s.status_code, s.get_data(as_text=True))
        return

    token = (s.get_json() or {}).get('token')
    headers = {"Authorization": f"Bearer {token}"}

    cases = [
        {
            "name": "FORCED_CONFLICT_STEM_BORDERLINE",
            "category": "STEM",
            "answers": [5, 5, 4, 3, 3, 1, 1, 1, 1, 1],
            "interests_text": "art, storytelling, design, fashion, media",
        }
    ]

    for case in cases:
        print("\n===", case["name"], "===")
        print("input", case)

        rec = c.post('/recommend', json={"category": case['category'], "answers": case['answers']}, headers=headers)
        rj = rec.get_json(silent=True) or {}
        rec_obj = rj.get('recommendation') or {}
        rec_career = rec_obj.get('career') or (((rj.get('recommendations') or {}).get('careers') or [''])[0])
        print("recommend", rec.status_code, "career=", rec_career, "score=", rj.get('score'), "source=", rec_obj.get('source'))

        fit_payload = {
            "marks": 52,
            "subject_preference": "humanities",
            "learning_speed": "slow",
            "technical_skills": {"programming": 2, "problem-solving": 3},
            "soft_skills": {"communication": 8, "teamwork": 7},
            "interests": ["art", "writing", "design"],
            "exploration_depth": 45,
            "consistency_score": 42,
            "personality_traits": {
                "team_preference": "team",
                "structure": "flexible",
                "risk_tolerance": "moderate",
                "stress_tolerance": 40,
            },
            "logical_score": 3,
            "creative_score": 9,
            "analytical_score": 3,
            "answers": case['answers'],
            "category": case['category'],
        }
        fit = c.post('/fit-score/report/Engineer', json=fit_payload)
        fj = fit.get_json(silent=True) or {}
        fit_rec = ((fj.get('recommendation') or {}).get('career') or '')
        fit_overall = (((fj.get('report') or {}).get('career_fit') or {}).get('overall_score'))
        print("fit", fit.status_code, "overall=", fit_overall, "rec=", fit_rec)

        chat = c.post('/counselor/chat', json={
            "message": "Based on my profile, which career should I focus on?",
            "context": {
                "category": case['category'],
                "answers": case['answers'],
                "career": rec_career,
                "interests": case.get('interests_text', "art, writing, storytelling"),
            },
        }, headers=headers)
        cj = chat.get_json(silent=True) or {}
        chat_rec = ((cj.get('recommendation') or {}).get('career') or '')
        reply = (cj.get('reply') or '')
        print("chat", chat.status_code, "rec=", chat_rec, "reply_head=", reply[:140].replace('\n', ' '))

        # Legacy counselor endpoint without locked-career enforcement path
        ask = c.post('/counselor/ask', json={
            "question": "I love art and storytelling. Which field should I choose?",
            "student_context": {
                "category": case['category'],
                "answers": case['answers'],
                "interests": case.get('interests_text', "art, writing, storytelling"),
                "marks10": 92,
                "marks12": 90,
            },
        })
        aj = ask.get_json(silent=True) or {}
        print("ask", ask.status_code, "answer_head=", (aj.get('answer') or '')[:180].replace('\n', ' '))

        cwi = c.post('/api/cwi', json={
            "career": rec_career or 'Engineer',
            "interest": 35,
            "skill": 28,
            "academics": 52,
            "personality": 62,
            "demand": 78,
        })
        wj = cwi.get_json(silent=True) or {}
        print("cwi", cwi.status_code, "career=", wj.get('career'), "cwi=", wj.get('cwi'), "label=", wj.get('label'))


if __name__ == "__main__":
    run_manual_conflict_probe()
