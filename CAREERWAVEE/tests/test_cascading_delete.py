"""
Cascading Deletion Verification Test (tests/test_cascading_delete.py)
Confirms zero orphaned rows remain in any database table after user account deletion.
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
def setup_db():
    init_db()


def test_cascading_delete_all_tables():
    """Verify that deleting a user removes all rows in users, profiles, feedback, history, guardrails, otp_codes, failed_logins."""
    timestamp = int(time.time() * 1000)
    email = f"cascading_test_{timestamp}@careerwave.io"
    password = "StrongPassword123!"

    # 1. Create user
    user = create_user(email, password)
    assert user is not None
    user_id = user["id"]

    # 2. Attach data to all related tables
    update_profile(user_id, {
        "full_name": "Cascading Test User",
        "marks_10th": 88.5,
        "marks_12th": 91.0,
        "favorite_subject": "Mathematics",
        "career_goal": "Data Scientist"
    })

    save_recommendation_feedback(user_id, "STEM", "Data Scientist", 1, '{"answers": [5, 5, 5, 5, 5]}')
    append_conversation_message(user_id, "user", "How do I become a Data Scientist?")
    append_conversation_message(user_id, "assistant", "Study mathematics, statistics, and programming.")
    log_guardrail_event(user_id, "STEM", "Doctor", "Data Scientist", "Category whitelist guardrail override")
    record_failed_login(email)
    otp_code = create_reset_token(email)
    assert len(otp_code) == 6

    # 3. Assert rows exist prior to deletion
    conn = get_db()
    assert conn.execute("SELECT COUNT(*) AS c FROM users WHERE id = ?", (user_id,)).fetchone()["c"] == 1
    assert conn.execute("SELECT COUNT(*) AS c FROM profiles WHERE user_id = ?", (user_id,)).fetchone()["c"] == 1
    assert conn.execute("SELECT COUNT(*) AS c FROM recommendation_feedback WHERE user_id = ?", (user_id,)).fetchone()["c"] == 1
    assert conn.execute("SELECT COUNT(*) AS c FROM counselor_history WHERE user_id = ?", (user_id,)).fetchone()["c"] == 2
    assert conn.execute("SELECT COUNT(*) AS c FROM guardrail_events WHERE user_id = ?", (user_id,)).fetchone()["c"] == 1
    assert conn.execute("SELECT COUNT(*) AS c FROM otp_codes WHERE email = ?", (email,)).fetchone()["c"] == 1
    assert conn.execute("SELECT COUNT(*) AS c FROM failed_logins WHERE email = ?", (email,)).fetchone()["c"] == 1
    conn.close()

    # 4. Perform atomic cascading delete
    deleted = delete_user(user_id)
    assert deleted is True

    # 5. Assert ZERO rows remain in any database table
    conn = get_db()
    tables_to_check = [
        ("users", "id", user_id),
        ("profiles", "user_id", user_id),
        ("recommendation_feedback", "user_id", user_id),
        ("counselor_history", "user_id", user_id),
        ("guardrail_events", "user_id", user_id),
        ("otp_codes", "email", email),
        ("failed_logins", "email", email),
    ]

    for table, col, val in tables_to_check:
        query = f"SELECT COUNT(*) AS c FROM {table} WHERE {col} = ?"
        count = conn.execute(query, (val,)).fetchone()["c"]
        assert count == 0, f"Orphaned row found in table {table} for {col}={val}"

    conn.close()
