"""
Phase 3 Task 4 Input Validation Test Suite (tests/test_input_validation.py)
"""

import sys
import uuid
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import routers.auth as auth_router
from app import app
from services.validation import ValidationError, validate_bounded_number, validate_int_id


@pytest.fixture(autouse=True)
def _reset():
    auth_router._rl_store.clear()
    app.config["TESTING"] = True
    yield
    auth_router._rl_store.clear()


def _authed_client():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    r = c.post(
        "/api/auth/signup",
        json={
            "name": "Val User",
            "email": f"val_{suffix}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert r.status_code == 201
    csrf = c.get_cookie("csrf_token").value
    return c, csrf


def test_malformed_json_non_object_and_unsupported_media_type():
    c, csrf = _authed_client()

    # Unsupported Content-Type -> 415
    r_415 = c.post(
        "/api/scout",
        data="message=hello",
        content_type="text/plain",
        headers={"X-CSRF-Token": csrf},
    )
    assert r_415.status_code == 415
    assert r_415.get_json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

    # Malformed JSON -> 400 INVALID_JSON
    r_bad_json = c.post(
        "/api/scout",
        data="{not valid json",
        content_type="application/json",
        headers={"X-CSRF-Token": csrf},
    )
    assert r_bad_json.status_code == 400
    assert r_bad_json.get_json()["error"]["code"] == "INVALID_JSON"

    # JSON array instead of object -> 400
    r_list = c.post(
        "/api/scout",
        json=["hello"],
        headers={"X-CSRF-Token": csrf},
    )
    assert r_list.status_code == 400
    assert r_list.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_oversized_messages_and_resume_content_rejected():
    c, csrf = _authed_client()

    long_msg = "x" * 4001
    for path, key in [
        ("/api/scout", "message"),
        ("/chat", "message"),
        ("/counselor/ask", "question"),
        ("/counselor/chat", "message"),
    ]:
        resp = c.post(path, json={key: long_msg}, headers={"X-CSRF-Token": csrf})
        assert resp.status_code == 400, f"{path} accepted oversized input"
        assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"

    r_res = c.post(
        "/resume/enhance",
        json={"section": "objective", "content": "y" * 20001},
        headers={"X-CSRF-Token": csrf},
    )
    assert r_res.status_code == 400
    assert r_res.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_fit_score_ungarded_get_json_fixed():
    c = app.test_client()
    r = c.post("/fit-score/dimensions", data="{bad", content_type="application/json")
    assert r.status_code == 400
    assert r.get_json()["error"]["code"] == "INVALID_JSON"


def test_bounded_number_and_int_id_validators():
    assert validate_bounded_number("85.5", "score", min_val=0, max_val=100) == 85.5
    with pytest.raises(ValidationError):
        validate_bounded_number(True, "score", min_val=0, max_val=100)
    with pytest.raises(ValidationError):
        validate_bounded_number(float("nan"), "score", min_val=0, max_val=100)
    with pytest.raises(ValidationError):
        validate_bounded_number(float("inf"), "score", min_val=0, max_val=100)
    with pytest.raises(ValidationError):
        validate_bounded_number(101, "score", min_val=0, max_val=100)

    assert validate_int_id("42", "user_id") == 42
    with pytest.raises(ValidationError):
        validate_int_id(True, "user_id")
    with pytest.raises(ValidationError):
        validate_int_id(0, "user_id")
