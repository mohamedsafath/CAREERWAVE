import time
import uuid

import pytest

from database import (
    append_conversation_message,
    authenticate_user,
    clear_conversation_history,
    create_user,
    get_conversation_history,
    get_feedback_summary,
    get_profile,
    save_recommendation_feedback,
    update_profile,
)
from services.ml_recommender import predict_role_with_confidence
from services.survey_engine import calculate_score


@pytest.mark.parametrize(
    "path,method,payload,expected",
    [
        ("/api/auth/signup", "post", {"email": "bad", "password": "short"}, {400}),
        ("/api/auth/login", "post", {"email": "", "password": ""}, {400}),
        ("/survey/STEM", "get", None, {200}),
        ("/survey/INVALID", "get", None, {400}),
        ("/api/cwi-dashboard", "get", None, {200, 500}),
        ("/api/master-dashboard", "get", None, {200, 404, 500}),
    ],
)
def test_public_endpoints_basic(client, path, method, payload, expected):
    if method == "get":
        resp = client.get(path)
    else:
        resp = client.post(path, json=payload)
    assert resp.status_code in expected, resp.get_data(as_text=True)


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({}, 400),
        ({"category": "STEM", "answers": []}, 400),
        ({"category": "INVALID", "answers": [3] * 10}, 400),
        ({"category": "STEM", "answers": [3] * 10}, 200),
        ({"category": "STEM", "answers": [999] * 10}, 200),
    ],
)
def test_recommend_endpoint_validation(client, auth_headers, payload, expected):
    resp = client.post("/recommend", json=payload, headers=auth_headers)
    assert resp.status_code == expected, resp.get_data(as_text=True)


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({}, 400),
        ({"career": "Engineer", "rating": 1}, 200),
        ({"career": "Engineer", "rating": -1}, 200),
        ({"career": "", "rating": 1}, 400),
        ({"career": "Engineer", "rating": 999}, 400),
    ],
)
def test_feedback_endpoint(client, auth_headers, payload, expected):
    resp = client.post("/recommend/feedback", json=payload, headers=auth_headers)
    assert resp.status_code == expected, resp.get_data(as_text=True)


def test_auth_profile_crud(client, auth_headers):
    me = client.get("/api/auth/me", headers=auth_headers)
    assert me.status_code == 200

    payload = {
        "full_name": "QA Regression",
        "marks_10th": 88,
        "marks_12th": 91,
        "skills": "python,sql",
        "career_goal": "Data Scientist",
    }
    upd = client.put("/api/auth/profile", json=payload, headers=auth_headers)
    assert upd.status_code == 200

    profile = client.get("/api/auth/profile", headers=auth_headers)
    assert profile.status_code == 200
    data = profile.get_json()["profile"]
    assert data["full_name"] == "QA Regression"


def test_fit_score_routes_smoke(client):
    dims = client.post("/fit-score/dimensions", json={"marks": 82, "interests": ["tech"]})
    assert dims.status_code == 200

    conf = client.post(
        "/fit-score/confidence-level",
        json={"completeness_score": 80, "consistency_score": 75, "time_minutes": 20},
    )
    assert conf.status_code == 200

    health = client.get("/fit-score/health")
    assert health.status_code == 200


def test_service_preprocessing_integrity():
    out = calculate_score("ARTS", [5, "x", None, 2, 3, 4, 1, 5, 2, 3])
    assert "score" in out
    assert "strength" in out
    assert isinstance(out["answers"], list)


@pytest.mark.parametrize(
    "answers",
    [
        [1, 1, 1, 1, 1],
        [5, 5, 5, 5, 5],
        [3, 2, 4, 1, 5],
        [9, -1, 0, 99, 2],
    ],
)
def test_model_inference_contract(answers):
    role, conf = predict_role_with_confidence(answers)
    assert isinstance(role, str)
    assert 0.0 <= conf <= 1.0


def test_database_crud_and_transaction_safety():
    email = f"dbqa_{uuid.uuid4().hex[:8]}@example.com"
    user = create_user(email, "QaStrong!123")
    assert user["email"] == email

    auth = authenticate_user(email, "QaStrong!123")
    assert auth.get("token")

    profile = update_profile(user["id"], {"full_name": "DB QA", "marks_10th": 77})
    assert profile["full_name"] == "DB QA"
    assert get_profile(user["id"])["marks_10th"] == 77

    append_conversation_message(user["id"], "user", "hello")
    append_conversation_message(user["id"], "assistant", "hi")
    history = get_conversation_history(user["id"])
    assert len(history) >= 2

    save_recommendation_feedback(user["id"], "STEM", "Engineer", 1)
    summary = get_feedback_summary()
    assert isinstance(summary, list)

    clear_conversation_history(user["id"])
    assert get_conversation_history(user["id"]) == []


def test_extreme_payload_stability(client, auth_headers):
    huge_answers = [5] * 1000
    payload = {"category": "STEM", "answers": huge_answers}

    t0 = time.perf_counter()
    resp = client.post("/recommend", json=payload, headers=auth_headers)
    elapsed = time.perf_counter() - t0

    assert resp.status_code in (200, 400)
    assert elapsed < 2.0, f"recommend too slow: {elapsed:.3f}s"
