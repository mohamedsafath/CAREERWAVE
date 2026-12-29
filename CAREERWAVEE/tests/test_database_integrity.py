"""
Phase 3 Task 4 Database Integrity, Indexing & Cleanup Test Suite (tests/test_database_integrity.py)
"""

import sqlite3
import sys
import time
import uuid
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import database as db


def test_db_connection_context_manager_closes_and_rolls_back():
    with db.db_connection() as conn:
        fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        bt = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        assert fk == 1
        assert bt >= 1000

    # Connection is closed after exiting context manager
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")

    # Exception triggers rollback
    suffix = uuid.uuid4().hex[:8]
    email = f"rb_{suffix}@example.com"
    with pytest.raises(RuntimeError):
        with db.db_connection() as conn2:
            conn2.execute("INSERT INTO users (email, password) VALUES (?, ?)", (email, "hash"))
            raise RuntimeError("boom")
    assert db.get_user_by_email(email) is None


def test_indexes_exist_and_explain_query_plan_uses_them():
    db.init_db()
    with db.db_connection() as conn:
        indexes = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        expected = {
            "idx_prt_user_id",
            "idx_prt_expires_at",
            "idx_user_sessions_user_id",
            "idx_user_sessions_expires",
            "idx_user_sessions_active",
            "idx_counselor_history_user_id",
            "idx_recommendation_feedback_user_id",
            "idx_otp_codes_email",
            "idx_guardrail_events_created_at",
        }
        assert expected.issubset(indexes)

        plan_hist = " ".join(
            str(r["detail"])
            for r in conn.execute(
                "EXPLAIN QUERY PLAN SELECT * FROM counselor_history WHERE user_id = 1"
            ).fetchall()
        )
        assert "idx_counselor_history_user_id" in plan_hist

        plan_sess = " ".join(
            str(r["detail"])
            for r in conn.execute(
                "EXPLAIN QUERY PLAN SELECT * FROM user_sessions WHERE user_id = 1 AND revoked_at IS NULL"
            ).fetchall()
        )
        assert "idx_user_sessions" in plan_sess


def test_integrity_check_and_safe_expired_record_cleanup():
    db.init_db()
    res = db.run_db_integrity_check()
    assert res["integrity_ok"] is True
    assert res["foreign_key_violations"] == []

    suffix = uuid.uuid4().hex[:8]
    user = db.create_user(f"clean_{suffix}@example.com", "StrongPass123!")
    uid = user["id"]

    active_tok = db.create_session_token(uid)
    _, valid_reset = db.create_password_reset_record(uid, ttl_seconds=900)

    # Insert an expired session, an expired reset token, and an expired OTP
    with db.db_connection() as conn:
        conn.execute(
            "INSERT INTO user_sessions (user_id, token_digest, expires_at) VALUES (?, ?, datetime('now', '-1 day'))",
            (uid, f"expired_sess_{suffix}"),
        )
        conn.execute(
            "INSERT INTO password_reset_tokens (user_id, token_digest, expires_at) VALUES (?, ?, datetime('now', '-1 day'))",
            (uid, f"expired_prt_{suffix}"),
        )
        conn.execute(
            "INSERT INTO otp_codes (email, otp_hash, expires_at) VALUES (?, ?, datetime('now', '-1 day'))",
            (user["email"], "oldhash"),
        )
        conn.commit()

    t0 = time.perf_counter()
    summary = db.cleanup_expired_records()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms >= 0.0
    assert summary["deleted_sessions"] >= 1
    assert summary["deleted_reset_tokens"] >= 1
    assert summary["deleted_otp_codes"] >= 1

    # Active session and valid reset token must still be intact
    assert db.get_user_by_token(active_tok) is not None
    assert db.consume_password_reset_token(valid_reset, "UpdatedPass123!") == uid
