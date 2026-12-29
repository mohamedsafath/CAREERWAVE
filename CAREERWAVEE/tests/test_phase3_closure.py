"""
Phase 3, Task 6 Closure Verification Suite (tests/test_phase3_closure.py)
Verifies cross-user isolation, admin-only access, OpenAPI runtime route alignment,
database integrity, and ML/deterministic guardrail preservation.
"""

import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import database as db
import routers.auth as auth_router
from app import app


@pytest.fixture(autouse=True)
def _reset():
    auth_router._rl_store.clear()
    app.config["TESTING"] = True
    yield
    auth_router._rl_store.clear()


def _signup_client(prefix="p3"):
    c = app.test_client()
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    r = c.post(
        "/api/auth/signup",
        json={"name": f"User {prefix}", "email": email, "password": "StrongPassword123!"},
    )
    assert r.status_code == 201
    csrf = c.get_cookie("csrf_token").value
    return c, email, csrf


def test_admin_and_cross_user_authorization_matrix():
    user_a, email_a, csrf_a = _signup_client("ua")
    user_b, email_b, csrf_b = _signup_client("ub")
    admin_c, email_admin, csrf_admin = _signup_client("adm")

    # Regular users cannot access admin endpoints
    assert user_a.get("/api/auth/admin-check").status_code == 403
    assert user_a.get("/api/auth/admin/stats").status_code == 403
    assert user_a.get("/api/auth/admin/users").status_code == 403
    assert user_a.post(
        "/api/auth/admin/promote",
        json={"email": email_b},
        headers={"X-CSRF-Token": csrf_a},
    ).status_code == 403

    # Promote admin_c in DB and verify admin access works
    assert db.promote_to_admin(email_admin) is True
    assert admin_c.get("/api/auth/admin-check").status_code == 200
    assert admin_c.get("/api/auth/admin/stats").status_code == 200
    assert admin_c.get("/api/auth/admin/users").status_code == 200

    # Cross-user profile isolation: user_b updating profile does not affect user_a
    assert user_a.put(
        "/api/auth/profile",
        json={"full_name": "Alpha Student"},
        headers={"X-CSRF-Token": csrf_a},
    ).status_code == 200
    assert user_b.put(
        "/api/auth/profile",
        json={"full_name": "Beta Student"},
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 200
    assert user_a.get("/api/auth/profile").get_json()["profile"]["full_name"] == "Alpha Student"
    assert user_b.get("/api/auth/profile").get_json()["profile"]["full_name"] == "Beta Student"


def test_openapi_paths_match_runtime_flask_routes():
    spec_text = (REPO_ROOT / "docs" / "openapi.yaml").read_text(encoding="utf-8")
    runtime_rules = {rule.rule for rule in app.url_map.iter_rules()}
    expected_openapi_paths = [
        "/healthz",
        "/api/auth/csrf-token",
        "/api/auth/signup",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/forgot-password",
        "/api/auth/reset-password",
        "/survey/<category>",
        "/recommend",
        "/api/cwi",
        "/api/scout",
        "/download/pdf",
        "/download/pdf/status/<task_id>",
        "/download/pdf/result/<task_id>",
    ]
    for route in expected_openapi_paths:
        assert route in runtime_rules, f"Missing runtime route: {route}"
        openapi_path = route.replace("<", "{").replace(">", "}")
        assert f"  {openapi_path}:" in spec_text, f"Missing OpenAPI path: {openapi_path}"


def test_sqlite_schema_integrity_and_ml_guardrails():
    db.init_db()
    integrity = db.run_db_integrity_check()
    assert integrity["integrity_ok"] is True
    assert integrity["foreign_key_violations"] == []

    with db.db_connection() as conn:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert len(tables) == 10

    c, _, csrf = _signup_client("mlchk")
    for cat in ("STEM", "CREATIVE", "FINANCE", "MEDICAL"):
        rec = c.post(
            "/recommend",
            json={"category": cat, "answers": [5] * 10},
            headers={"X-CSRF-Token": csrf},
        )
        assert rec.status_code == 200
        body = rec.get_json()
        assert body["category"] == cat
        assert body["experimental_ml"]["enabled"] is False
