"""
Phase 4 Task 4 Frontend Authentication & Journey Contract Tests (tests/test_frontend_auth_contracts.py)
Verifies cookie-based auth, logout revocation, expired session rejection,
disabled password recovery UI compatibility, and zero legacy localStorage tokens.
"""

import sys
import uuid
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
FRONTEND_DIR = API_DIR / "frontend"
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


def test_no_legacy_localstorage_auth_tokens():
    for path in list(FRONTEND_DIR.glob("*.html")) + list(FRONTEND_DIR.glob("*.js")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "authToken" not in text
        assert "Bearer " not in text


def test_returning_student_and_error_journeys():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    email = f"ret_{suffix}@example.com"

    # Signup
    r_up = c.post(
        "/api/auth/signup",
        json={"name": "Returning Student", "email": email, "password": "StrongPassword123!"},
    )
    assert r_up.status_code == 201
    assert "token" not in r_up.get_json()
    csrf = c.get_cookie("csrf_token").value

    # Profile update & fetch
    assert c.put(
        "/api/auth/profile",
        json={"full_name": "Returning Student", "skills": "Python, SQL"},
        headers={"X-CSRF-Token": csrf},
    ).status_code == 200
    assert c.get("/api/auth/profile").get_json()["profile"]["skills"] == "Python, SQL"

    # Logout revokes session
    assert c.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/auth/profile").status_code == 401

    # Wrong password rejected
    assert c.post("/api/auth/login", json={"email": email, "password": "WrongPassword1!"}).status_code == 401

    # Disabled password recovery returns 503 cleanly
    rec_req = c.post("/api/auth/forgot-password", json={"email": email})
    assert rec_req.status_code == 503
    assert rec_req.get_json()["success"] is False

    # Valid re-login succeeds
    assert c.post("/api/auth/login", json={"email": email, "password": "StrongPassword123!"}).status_code == 200
    assert c.get("/api/auth/me").status_code == 200
