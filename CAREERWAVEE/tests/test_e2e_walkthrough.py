"""
End-to-End Walkthrough Verification Test (tests/test_e2e_walkthrough.py)
Validates the full user journey: signup -> login -> survey -> recommendation -> fit score -> mindmap -> counselor -> logout.
"""

import sys
import time
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_full_user_lifecycle_walkthrough(client):
    """Walk full user lifecycle from signup to logout."""
    timestamp = int(time.time() * 1000)
    email = f"e2e_walkthrough_{timestamp}@careerwave.io"
    password = "SecurePassword123!"

    # 1. Signup
    resp = client.post("/api/auth/signup", json={"email": email, "password": password})
    assert resp.status_code == 201
    assert "session_token" in resp.headers.get("Set-Cookie", "")

    # 2. Login
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    assert "session_token" in resp.headers.get("Set-Cookie", "")

    # 3. Get User Profile
    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.get_json()["email"] == email

    # 4. Get STEM Survey
    resp = client.get("/survey/STEM")
    assert resp.status_code == 200
    survey_data = resp.get_json()
    assert "questions" in survey_data

    # 5. Submit STEM Survey Recommendation
    rec_payload = {
        "category": "STEM",
        "answers": [5] * 10,
        "marks10": 92,
        "marks12": 95,
        "skills": "Python, Machine Learning, Data Structures"
    }
    resp = client.post("/recommend", json=rec_payload)
    assert resp.status_code == 200
    rec_data = resp.get_json()
    recommended_career = rec_data.get("recommendation", {}).get("career") or rec_data.get("career")
    assert recommended_career is not None

    # 6. Fit Score Report
    fit_payload = {
        "student_id": "STU_E2E",
        "marks": 92,
        "subject_preference": "science",
        "technical_skills": {"programming": 9},
        "interests": ["AI", "coding"]
    }
    resp = client.post(f"/fit-score/report/{recommended_career}", json=fit_payload)
    assert resp.status_code == 200
    fit_data = resp.get_json()
    assert "report" in fit_data or "career_fit" in fit_data

    # 7. Career Mindmap JSON & Image
    resp = client.get(f"/api/career-mindmap?career={recommended_career}")
    assert resp.status_code == 200
    resp = client.get(f"/api/career-mindmap-image?career={recommended_career}")
    assert resp.status_code == 200

    # 8. Counselor Chat Stream
    counselor_payload = {"message": "How do I build a portfolio for this career?"}
    resp = client.post("/counselor/chat", json=counselor_payload)
    assert resp.status_code == 200

    # 9. Logout
    resp = client.post("/api/auth/logout")
    assert resp.status_code == 200

    # 10. Verify /api/auth/me returns 401 after logout
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
