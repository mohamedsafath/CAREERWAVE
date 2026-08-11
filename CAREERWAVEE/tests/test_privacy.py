"""
Privacy Integration Tests for CareerWave (tests/test_privacy.py)
Verifies cascading user account deletion across all database tables.
"""

import sys
import time
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import pytest
from database import (
    init_db,
    get_db,
    create_user,
    update_profile,
    save_recommendation_feedback,
    append_conversation_message,
    log_guardrail_event,
    record_failed_login,
    create_reset_token,
    delete_user,
)


@pytest.fixture(autouse=True)
def setup_test_database():
    """Initialize test database."""
    init_db()


def test_cascading_user_deletion_privacy():
    """Verify that deleting a user removes all corresponding rows across all database tables."""
    email = f"privacy_cascade_{int(time.time())}@example.com"
    user = create_user(email, "CascadePass123!")
    user_id = user["id"]

    # Insert mock user data into all tables
    update_profile(user_id, {"full_name": "Privacy Test User", "marks_10th": 90.0, "marks_12th": 92.5})
    save_recommendation_feedback(user_id, "STEM", "Software Engineer", 1, '{"answers":[5,5,5,5,5]}')
    append_conversation_message(user_id, "user", "What is software engineering?")
    log_guardrail_event(user_id, "STEM", "Doctor", "Software Engineer", "Whitelist rule override")
    record_failed_login(email)
    create_reset_token(email)

    # Perform atomic cascading deletion
    deleted = delete_user(user_id)
    assert deleted is True

    # Verify zero orphaned rows remain across all database tables
    conn = get_db()
    assert conn.execute("SELECT COUNT(*) AS c FROM users WHERE id = ?", (user_id,)).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM profiles WHERE user_id = ?", (user_id,)).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM recommendation_feedback WHERE user_id = ?", (user_id,)).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM counselor_history WHERE user_id = ?", (user_id,)).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM guardrail_events WHERE user_id = ?", (user_id,)).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM otp_codes WHERE email = ?", (email,)).fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) AS c FROM failed_logins WHERE email = ?", (email,)).fetchone()["c"] == 0
    conn.close()
