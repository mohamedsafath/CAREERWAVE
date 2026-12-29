"""
Phase 3 Task 2 Security Hardening Test Suite (tests/test_security_hardening.py)
Covers SECRET_KEY production enforcement, cookie-first auth, hashed session tokens,
CSRF protection, endpoint authorization, IDOR ownership checks, security headers,
frontend authToken/XSS hygiene, and end-to-end authenticated user workflow.
"""

import hashlib
import os
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest
from flask import Flask

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
FRONTEND_DIR = API_DIR / "frontend"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import database as db
import routers.auth as auth_router
from app import app
from services.security import configure_app_security


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    auth_router._rl_store.clear()
    yield
    auth_router._rl_store.clear()


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def _signup_user(client, prefix="sec"):
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    resp = client.post(
        "/api/auth/signup",
        json={
            "name": f"Test {prefix}",
            "username": f"{prefix}_{suffix}",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201, resp.get_data(as_text=True)
    csrf_cookie = client.get_cookie("csrf_token")
    csrf = csrf_cookie.value if csrf_cookie else ""
    return email, resp.get_json(), csrf


# 1. Production SECRET_KEY enforcement
def test_production_secret_key_enforcement(monkeypatch):
    test_app = Flask("sec_test")
    monkeypatch.setenv("CAREERWAVE_ENV", "production")
    monkeypatch.delenv("CAREERWAVE_SECRET_KEY", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        configure_app_security(test_app)

    monkeypatch.setenv("CAREERWAVE_SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError):
        configure_app_security(test_app)

    monkeypatch.setenv("CAREERWAVE_SECRET_KEY", "x" * 48)
    configure_app_security(test_app)
    assert test_app.config["SECRET_KEY"] == "x" * 48


# 2. Browser signup/login omit raw token; API client gets token; generic signup error
def test_cookie_auth_omits_raw_token_and_generic_duplicate_signup(client):
    email, body, _ = _signup_user(client, "browser")
    assert "token" not in body
    session_cookie = client.get_cookie("session_token")
    csrf_cookie = client.get_cookie("csrf_token")
    assert session_cookie is not None
    assert session_cookie.http_only is True
    assert csrf_cookie is not None

    # Duplicate signup returns generic 400 without revealing account existence
    dup = client.post(
        "/api/auth/signup",
        json={"name": "Dup", "email": email, "password": "StrongPassword123!"},
    )
    assert dup.status_code == 400
    assert "already exists" not in dup.get_json().get("message", "").lower()

    # Explicit API client header still receives token
    api_login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
        headers={"X-API-Client": "1"},
    )
    assert api_login.status_code == 200
    assert "token" in api_login.get_json()


# 3. Session tokens stored as SHA-256 digests and invalidated on logout
def test_session_token_hashed_in_db_and_invalidated_on_logout(client):
    email, _, csrf = _signup_user(client, "hashcheck")
    raw_cookie = client.get_cookie("session_token")
    assert raw_cookie is not None
    raw_token = raw_cookie.value

    conn = sqlite3.connect(db.DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT session_token FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    assert row is not None
    stored_token = row["session_token"]
    assert stored_token != raw_token
    assert stored_token == hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    # Logout invalidates session
    logout_resp = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout_resp.status_code == 200
    assert db.get_user_by_token(raw_token) is None

    me_after = client.get("/api/auth/me")
    assert me_after.status_code == 401


# 4. Protected AI, PDF, and behavioral endpoints reject unauthenticated requests
@pytest.mark.parametrize(
    "method,path,payload",
    [
        ("POST", "/api/scout", {"message": "hello"}),
        ("POST", "/chat", {"message": "hello"}),
        ("POST", "/resume/enhance", {"section": "objective", "content": "Build ML systems"}),
        ("POST", "/recommend/dynamic", {"category": "STEM", "answers": [5] * 10}),
        ("POST", "/counselor/ask", {"question": "What should I study?"}),
        ("POST", "/counselor/profile-analysis", {"skills": "Python"}),
        ("POST", "/counselor/ask-question", {"question": "Next steps?"}),
        ("POST", "/download/pdf", {"career": "Data Scientist"}),
        ("GET", "/download/pdf/status/nonexistent", None),
        ("GET", "/download/pdf/result/nonexistent", None),
        ("POST", "/fit-score/track-behavior", {"student_id": "1", "event": "view"}),
        ("GET", "/fit-score/behavioral-insights/1", None),
    ],
)
def test_protected_endpoints_require_auth(client, method, path, payload):
    if method == "POST":
        resp = client.post(path, json=payload)
    else:
        resp = client.get(path)
    assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"


# 5. PDF task ownership (IDOR prevention)
def test_pdf_task_ownership_enforced():
    app.config["TESTING"] = True
    client_a = app.test_client()
    client_b = app.test_client()
    _, _, csrf_a = _signup_user(client_a, "pdf_a")
    _signup_user(client_b, "pdf_b")

    enqueue = client_a.post(
        "/download/pdf",
        json={"career": "Data Scientist", "student_name": "Student A"},
        headers={"X-Async-Task": "1", "X-CSRF-Token": csrf_a},
    )
    assert enqueue.status_code == 202
    task_id = enqueue.get_json()["task_id"]

    # User B cannot view status or download User A's PDF task
    status_b = client_b.get(f"/download/pdf/status/{task_id}")
    assert status_b.status_code == 403
    result_b = client_b.get(f"/download/pdf/result/{task_id}")
    assert result_b.status_code == 403

    # User A can view status
    status_a = client_a.get(f"/download/pdf/status/{task_id}")
    assert status_a.status_code == 200


# 6. Behavioral insights ownership (IDOR prevention)
def test_behavioral_ownership_enforced():
    app.config["TESTING"] = True
    client_a = app.test_client()
    client_b = app.test_client()
    _, _, csrf_a = _signup_user(client_a, "beh_a")
    _, _, csrf_b = _signup_user(client_b, "beh_b")

    raw_a = client_a.get_cookie("session_token").value
    id_a = str(db.get_user_by_token(raw_a)["id"])

    # User A can track and view their own behavioral insights
    track_a = client_a.post(
        "/fit-score/track-behavior",
        json={"student_id": id_a, "event": {"type": "career_view", "career": "Data Scientist"}},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert track_a.status_code in (200, 201)

    view_a = client_a.get(f"/fit-score/behavioral-insights/{id_a}")
    assert view_a.status_code == 200

    # User B cannot track or view User A's behavioral insights
    track_b = client_b.post(
        "/fit-score/track-behavior",
        json={"student_id": id_a, "event": {"type": "career_view"}},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert track_b.status_code == 403

    view_b = client_b.get(f"/fit-score/behavioral-insights/{id_a}")
    assert view_b.status_code == 403


# 7. CSRF enforcement on cookie-authenticated state-changing requests
def test_csrf_enforcement(client):
    _, _, csrf = _signup_user(client, "csrf")

    # Missing CSRF token -> 403
    no_csrf = client.put("/api/auth/profile", json={"full_name": "No CSRF"})
    assert no_csrf.status_code == 403

    # Mismatched CSRF token -> 403
    bad_csrf = client.put(
        "/api/auth/profile",
        json={"full_name": "Bad CSRF"},
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert bad_csrf.status_code == 403

    # Valid CSRF token -> 200
    ok_csrf = client.put(
        "/api/auth/profile",
        json={"full_name": "Valid CSRF"},
        headers={"X-CSRF-Token": csrf},
    )
    assert ok_csrf.status_code == 200

    # GET /api/auth/csrf-token issues cookie
    csrf_resp = client.get("/api/auth/csrf-token")
    assert csrf_resp.status_code == 200
    assert csrf_resp.get_json().get("csrf_token")


# 8. Security headers
def test_security_headers_present(client):
    resp = client.get("/api/auth/csrf-token")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "no-store" in resp.headers.get("Cache-Control", "")


# 9. Frontend static hygiene: no authToken/Bearer or password hash exposure
def test_frontend_no_auth_token_or_password_exposure():
    for html_or_js in list(FRONTEND_DIR.glob("*.html")) + list(FRONTEND_DIR.glob("*.js")):
        text = html_or_js.read_text(encoding="utf-8", errors="ignore")
        assert "authToken" not in text, f"Found authToken in {html_or_js.name}"
        assert "Bearer " not in text, f"Found Bearer token in {html_or_js.name}"
    script_text = (FRONTEND_DIR / "script.js").read_text(encoding="utf-8")
    assert "cwEscapeHtml" in script_text
    assert "data.password" not in script_text


# 10. End-to-end authenticated user workflow
def test_end_to_end_authenticated_user_workflow(client):
    email, _, csrf = _signup_user(client, "e2e_sec")

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["email"] == email

    prof = client.put(
        "/api/auth/profile",
        json={"full_name": "E2E Student", "skills": "Python, Math"},
        headers={"X-CSRF-Token": csrf},
    )
    assert prof.status_code == 200

    rec = client.post(
        "/recommend",
        json={"category": "STEM", "answers": [5, 4, 5, 4, 5, 4, 5, 4, 5, 4]},
        headers={"X-CSRF-Token": csrf},
    )
    assert rec.status_code == 200

    cwi = client.post(
        "/api/cwi",
        json={
            "category": "STEM",
            "career": "Software Engineer",
            "q1": 5, "q2": 4, "q3": 5, "q4": 4, "q5": 5,
            "interest": 85, "academics": 88,
            "skill": 80, "personality": 82, "demand": 90,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert cwi.status_code == 200
    assert "cwi" in cwi.get_json()

    # Logout and confirm session revoked
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    # Re-login and delete account
    relogin = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert relogin.status_code == 200
    new_csrf = client.get_cookie("csrf_token").value
    del_resp = client.delete("/api/auth/delete-account", headers={"X-CSRF-Token": new_csrf})
    assert del_resp.status_code == 200
    assert client.get("/api/auth/me").status_code == 401
