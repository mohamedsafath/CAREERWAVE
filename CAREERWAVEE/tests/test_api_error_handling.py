"""
Phase 3 Task 4 API Error Handling Test Suite (tests/test_api_error_handling.py)
"""

import sys
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import routers.auth as auth_router
from app import app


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
            "name": "Err User",
            "email": f"err_{suffix}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert r.status_code == 201
    csrf = c.get_cookie("csrf_token").value
    return c, csrf


def test_scout_missing_message_returns_400_and_offline_fallback_returns_200():
    c, csrf = _authed_client()

    r_empty = c.post("/api/scout", json={"message": "   "}, headers={"X-CSRF-Token": csrf})
    assert r_empty.status_code == 400
    body = r_empty.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"

    # Offline fallback (no GROQ_API_KEY) succeeds with 200 and non-empty reply
    r_ok = c.post("/api/scout", json={"message": "What skills for Data Science?"}, headers={"X-CSRF-Token": csrf})
    assert r_ok.status_code == 200
    assert r_ok.get_json().get("reply")
    assert r_ok.headers.get("X-Request-ID")


def test_scout_unexpected_exception_returns_500_without_leaking_details():
    c, csrf = _authed_client()
    with patch("services.llm_client.call_llm", side_effect=RuntimeError("sensitive-internal-secret")):
        r = c.post("/api/scout", json={"message": "Hello"}, headers={"X-CSRF-Token": csrf})
    assert r.status_code == 500
    body = r.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "SCOUT_ERROR"
    assert "sensitive-internal-secret" not in str(body)
    assert "Traceback" not in str(body)


def test_method_not_allowed_returns_standardized_json():
    c = app.test_client()
    r = c.delete("/api/auth/csrf-token")
    assert r.status_code == 405
    body = r.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "METHOD_NOT_ALLOWED"
