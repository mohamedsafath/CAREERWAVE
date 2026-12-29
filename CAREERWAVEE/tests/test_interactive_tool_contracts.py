"""
Phase 4 Task 5 Interactive Tool UX & Contract Tests (tests/test_interactive_tool_contracts.py)
Verifies Scout duplicate-submit lock/timeout/empty-state, offline AI fallback,
career mindmap list/data routes, and admin authorization boundaries.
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


def test_scout_js_has_lock_timeout_and_empty_state():
    js = (FRONTEND_DIR / "script.js").read_text(encoding="utf-8")
    assert "_scoutInFlight" in js
    assert "scoutEmptyState" in js
    assert "AbortController" in js
    assert "cwSetLoading(sendBtn" in js


def test_interactive_endpoints_and_admin_auth_boundaries():
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    assert c.post(
        "/api/auth/signup",
        json={"name": "Tool User", "email": f"tool_{suffix}@example.com", "password": "StrongPassword123!"},
    ).status_code == 201
    csrf = c.get_cookie("csrf_token").value

    # Scout offline fallback
    s_resp = c.post("/api/scout", json={"message": "What skills for Robotics?"}, headers={"X-CSRF-Token": csrf})
    assert s_resp.status_code == 200
    assert s_resp.get_json().get("reply")

    # Resume enhancement offline fallback
    r_resp = c.post(
        "/resume/enhance",
        json={"section": "objective", "content": "Looking for an ML internship."},
        headers={"X-CSRF-Token": csrf},
    )
    assert r_resp.status_code == 200
    assert r_resp.get_json().get("enhanced")

    # Mindmap list
    m_resp = c.get("/api/career-mindmap-list")
    assert m_resp.status_code == 200
    assert len(m_resp.get_json()["career_options"]) > 0

    # Non-admin blocked from admin endpoints
    assert c.get("/api/auth/admin/users").status_code == 403
