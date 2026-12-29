"""
Phase 3 Task 3 Password Recovery Security Test Suite (tests/test_password_recovery.py)
Tests disabled-by-default behavior, mock email delivery, digest-only reset tokens,
rate limiting, atomic single-use consumption, concurrency, multi-session revocation,
CSRF/referrer/cache headers, legacy DB migration, and the 14-step E2E recovery flow.
"""

import hashlib
import logging
import re
import sqlite3
import sys
import threading
import uuid
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
FRONTEND_DIR = API_DIR / "frontend"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import database as db
import routers.auth as auth_router
from app import app
from services.email_service import EmailDeliveryError, MockEmailProvider
from services.password_recovery import (
    GENERIC_RECOVERY_ACK,
    clear_recovery_rate_limits,
)


@pytest.fixture(autouse=True)
def _reset_state(monkeypatch):
    auth_router._rl_store.clear()
    clear_recovery_rate_limits()
    app.config["TESTING"] = True
    app.config.pop("EMAIL_PROVIDER", None)
    monkeypatch.delenv("CAREERWAVE_PASSWORD_RESET_ENABLED", raising=False)
    monkeypatch.delenv("CAREERWAVE_EMAIL_PROVIDER", raising=False)
    yield
    app.config.pop("EMAIL_PROVIDER", None)
    auth_router._rl_store.clear()
    clear_recovery_rate_limits()


def _enable_mock_recovery(monkeypatch, fail_with=None):
    provider = MockEmailProvider(fail_with=fail_with)
    monkeypatch.setenv("CAREERWAVE_PASSWORD_RESET_ENABLED", "true")
    monkeypatch.setenv("CAREERWAVE_PUBLIC_BASE_URL", "https://careerwave.example")
    app.config["EMAIL_PROVIDER"] = provider
    return provider


def _extract_token_from_email(msg: dict) -> str:
    m = re.search(r"token=([A-Za-z0-9_\-]+)", msg["text_body"])
    assert m, f"Reset token not found in email body: {msg['text_body']}"
    return m.group(1)


def _create_user(prefix="rec"):
    suffix = uuid.uuid4().hex[:8]
    email = f"{prefix}_{suffix}@example.com"
    user = db.create_user(email, "InitialPass123!")
    return user["id"], email


# 1. Configuration and feature availability
def test_recovery_disabled_by_default_and_without_provider(monkeypatch):
    client = app.test_client()
    r1 = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r1.status_code == 503
    r2 = client.post("/api/auth/reset-password", json={"token": "x" * 32, "new_password": "NewPassword123!"})
    assert r2.status_code == 503

    # Enabled flag without configured email provider still fails closed (503)
    monkeypatch.setenv("CAREERWAVE_PASSWORD_RESET_ENABLED", "true")
    monkeypatch.setenv("CAREERWAVE_EMAIL_PROVIDER", "disabled")
    r3 = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r3.status_code == 503


# 2. Generic acknowledgment, normalization, invalid/missing email, throttling
def test_forgot_password_generic_responses_and_validation(monkeypatch):
    provider = _enable_mock_recovery(monkeypatch)
    client = app.test_client()
    _, email = _create_user("gen")

    # Eligible email (mixed case + whitespace)
    r_ok = client.post("/api/auth/forgot-password", json={"email": f"  {email.upper()}  "})
    assert r_ok.status_code == 200
    assert r_ok.get_json()["message"] == GENERIC_RECOVERY_ACK
    assert len(provider.sent_messages) == 1
    assert "token" not in r_ok.get_json()

    # Nonexistent email returns identical generic message and sends no email
    r_missing = client.post("/api/auth/forgot-password", json={"email": "nonexistent@example.com"})
    assert r_missing.status_code == 200
    assert r_missing.get_json()["message"] == GENERIC_RECOVERY_ACK
    assert len(provider.sent_messages) == 1

    # Invalid / missing email
    assert client.post("/api/auth/forgot-password", json={}).status_code == 400
    assert client.post("/api/auth/forgot-password", json={"email": "not-an-email"}).status_code == 400


def test_recovery_rate_limiting_and_delivery_failure(monkeypatch):
    provider = _enable_mock_recovery(monkeypatch)
    client = app.test_client()
    user_id, email = _create_user("rl")

    # Per-account throttle triggers after 3 requests within window
    for _ in range(3):
        assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    throttled = client.post("/api/auth/forgot-password", json={"email": email})
    assert throttled.status_code == 429

    # Recovery throttling must NOT lock the user out of normal login
    login_ok = client.post("/api/auth/login", json={"email": email, "password": "InitialPass123!"})
    assert login_ok.status_code == 200

    # Delivery failure invalidates token and returns generic 200
    clear_recovery_rate_limits()
    provider.fail_with = EmailDeliveryError("SMTP timeout")
    csrf = client.get_cookie("csrf_token").value
    r_fail = client.post(
        "/api/auth/forgot-password",
        json={"email": email},
        headers={"X-CSRF-Token": csrf},
    )
    assert r_fail.status_code == 200
    assert r_fail.get_json()["message"] == GENERIC_RECOVERY_ACK

    conn = sqlite3.connect(db.DB_PATH)
    conn.row_factory = sqlite3.Row
    active_tokens = conn.execute(
        "SELECT id FROM password_reset_tokens WHERE user_id = ? AND consumed_at IS NULL AND invalidated_at IS NULL",
        (user_id,),
    ).fetchall()
    conn.close()
    assert len(active_tokens) == 0


# 3. Digest-only storage, expiration, multiple requests, single-use, concurrency
def test_token_digest_storage_expiry_and_multiple_requests(monkeypatch):
    provider = _enable_mock_recovery(monkeypatch)
    client = app.test_client()
    user_id, email = _create_user("tok")

    assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    tok1 = _extract_token_from_email(provider.sent_messages[-1])

    # Requesting a second reset invalidates tok1
    assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    tok2 = _extract_token_from_email(provider.sent_messages[-1])
    assert tok1 != tok2

    # Only SHA-256 digest is stored
    conn = sqlite3.connect(db.DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT token_digest, consumed_at, invalidated_at FROM password_reset_tokens WHERE user_id = ? ORDER BY id ASC",
        (user_id,),
    ).fetchall()
    assert len(rows) >= 2
    assert rows[-1]["token_digest"] == hashlib.sha256(tok2.encode("utf-8")).hexdigest()
    assert tok2 not in rows[-1]["token_digest"]
    assert rows[-2]["invalidated_at"] is not None

    # Expired token rejected
    conn.execute(
        "UPDATE password_reset_tokens SET expires_at = datetime('now', '-5 minutes') WHERE token_digest = ?",
        (hashlib.sha256(tok2.encode("utf-8")).hexdigest(),),
    )
    conn.commit()
    conn.close()

    r_old = client.post("/api/auth/reset-password", json={"token": tok1, "new_password": "NewPassword123!"})
    assert r_old.status_code == 400
    r_exp = client.post("/api/auth/reset-password", json={"token": tok2, "new_password": "NewPassword123!"})
    assert r_exp.status_code == 400


def test_concurrent_single_use_token_consumption(monkeypatch):
    provider = _enable_mock_recovery(monkeypatch)
    client = app.test_client()
    _, email = _create_user("conc")

    assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    raw_token = _extract_token_from_email(provider.sent_messages[-1])

    results = []
    barrier = threading.Barrier(2)

    def _attempt(new_pw):
        barrier.wait()
        try:
            db.consume_password_reset_token(raw_token, new_pw)
            results.append("ok")
        except ValueError:
            results.append("rejected")

    t1 = threading.Thread(target=_attempt, args=("ConcurrentPass1!",))
    t2 = threading.Thread(target=_attempt, args=("ConcurrentPass2!",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert sorted(results) == ["ok", "rejected"]


# 4. Password validation, 72-byte limit, mismatch, rollback
def test_password_validation_does_not_consume_token(monkeypatch):
    provider = _enable_mock_recovery(monkeypatch)
    client = app.test_client()
    _, email = _create_user("pwval")

    assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    raw_token = _extract_token_from_email(provider.sent_messages[-1])

    # Weak password, mismatch, and >72 UTF-8 bytes must fail without consuming token
    assert client.post("/api/auth/reset-password", json={"token": raw_token, "new_password": "short"}).status_code == 400
    assert client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword123!", "confirm_password": "OtherPassword123!"},
    ).status_code == 400
    assert client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "A1!" + "x" * 72},
    ).status_code == 400

    # Valid submission still succeeds because token was not consumed
    ok = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword123!", "confirm_password": "NewPassword123!"},
    )
    assert ok.status_code == 200


# 5. Browser security, Host header protection, no sensitive logging, CSRF
def test_recovery_browser_security_headers_csrf_and_logs(monkeypatch, caplog):
    provider = _enable_mock_recovery(monkeypatch)
    client = app.test_client()
    _, email = _create_user("sec")

    # Reset link uses CAREERWAVE_PUBLIC_BASE_URL, never untrusted Host header
    with caplog.at_level(logging.INFO):
        r_page = client.get("/forgot_password.html")
        assert r_page.status_code == 200
        assert r_page.headers.get("Referrer-Policy") == "no-referrer"
        assert "no-store" in r_page.headers.get("Cache-Control", "")

        csrf_cookie = client.get_cookie("csrf_token")
        assert csrf_cookie is not None

        # Missing CSRF header when csrf_token cookie is present -> 403
        r_no_csrf = client.post("/api/auth/forgot-password", json={"email": email})
        assert r_no_csrf.status_code == 403

        # Valid CSRF header + untrusted Host header
        r_req = client.post(
            "/api/auth/forgot-password",
            json={"email": email},
            headers={"X-CSRF-Token": csrf_cookie.value, "Host": "evil.attacker.example"},
        )
        assert r_req.status_code == 200
        assert "no-store" in r_req.headers.get("Cache-Control", "")

    msg = provider.sent_messages[-1]
    assert "https://careerwave.example/forgot_password.html?token=" in msg["text_body"]
    assert "evil.attacker.example" not in msg["text_body"]
    raw_token = _extract_token_from_email(msg)

    # Logs must never contain raw token or reset URL
    assert raw_token not in caplog.text

    html_text = (FRONTEND_DIR / "forgot_password.html").read_text(encoding="utf-8")
    assert 'name="referrer" content="no-referrer"' in html_text
    assert "localStorage" not in html_text


# 6. Legacy SQLite migration compatibility
def test_legacy_db_migration_preserves_users(tmp_path, monkeypatch):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL COLLATE NOCASE,
            password TEXT NOT NULL,
            session_token TEXT UNIQUE,
            reset_token TEXT,
            reset_token_expiry TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        INSERT INTO users (email, password) VALUES ('legacy@example.com', 'dummyhash');
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(db, "DB_PATH", legacy_db)
    db.init_db()

    conn2 = sqlite3.connect(str(legacy_db))
    tables = {r[0] for r in conn2.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert {"users", "user_sessions", "password_reset_tokens"}.issubset(tables)
    row = conn2.execute("SELECT email FROM users WHERE email='legacy@example.com'").fetchone()
    conn2.close()
    assert row is not None


# 7. End-to-end 14-step mock recovery & multi-session revocation workflow
def test_end_to_end_14_step_password_recovery_workflow(monkeypatch):
    provider = _enable_mock_recovery(monkeypatch)
    user_id, email = _create_user("e2e_rec")
    _, other_email = _create_user("other_user")

    session1 = app.test_client()
    session2 = app.test_client()
    other_session = app.test_client()

    # Step 2: Two separate active sessions + one unrelated user session
    assert session1.post("/api/auth/login", json={"email": email, "password": "InitialPass123!"}).status_code == 200
    assert session2.post("/api/auth/login", json={"email": email, "password": "InitialPass123!"}).status_code == 200
    assert other_session.post("/api/auth/login", json={"email": other_email, "password": "InitialPass123!"}).status_code == 200

    assert session1.get("/api/auth/me").status_code == 200
    assert session2.get("/api/auth/me").status_code == 200

    # Step 3-4: Request reset and retrieve link from mock email
    anon = app.test_client()
    assert anon.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    raw_token = _extract_token_from_email(provider.sent_messages[-1])

    # Step 5: DB contains only digest
    conn = sqlite3.connect(db.DB_PATH)
    conn.row_factory = sqlite3.Row
    rec_row = conn.execute(
        "SELECT token_digest FROM password_reset_tokens WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    conn.close()
    assert rec_row["token_digest"] == hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    # Step 6: Opening reset page does NOT consume token
    assert anon.get(f"/forgot_password.html?token={raw_token}").status_code == 200
    csrf = anon.get_cookie("csrf_token").value

    # Step 7-8: Submit new password
    reset_resp = anon.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "RecoveredPass99!", "confirm_password": "RecoveredPass99!"},
        headers={"X-CSRF-Token": csrf},
    )
    assert reset_resp.status_code == 200

    # Step 9: Token reuse rejected
    reuse_resp = anon.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPass99!", "confirm_password": "AnotherPass99!"},
        headers={"X-CSRF-Token": csrf},
    )
    assert reuse_resp.status_code == 400

    # Step 10-11: Old password rejected, new password succeeds
    assert anon.post("/api/auth/login", json={"email": email, "password": "InitialPass123!"}).status_code == 401
    assert anon.post("/api/auth/login", json={"email": email, "password": "RecoveredPass99!"}).status_code == 200

    # Step 12-14: Both original sessions revoked across protected endpoints; other user unaffected
    assert session1.get("/api/auth/me").status_code == 401
    assert session2.get("/api/auth/me").status_code == 401
    assert session1.post("/api/scout", json={"message": "hi"}, headers={"X-CSRF-Token": session1.get_cookie("csrf_token").value}).status_code == 401
    assert session2.get(f"/fit-score/behavioral-insights/{user_id}").status_code == 401
    assert other_session.get("/api/auth/me").status_code == 200
