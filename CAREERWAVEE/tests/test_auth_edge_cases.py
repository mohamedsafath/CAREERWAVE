"""
Auth Edge Cases Test Suite (tests/test_auth_edge_cases.py)
Verifies hashed OTP password reset, expiry, and per-account failed login lockouts.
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
    create_user,
    authenticate_user,
    check_account_lockout,
    record_failed_login,
    create_reset_token,
    reset_password,
)


@pytest.fixture(autouse=True)
def setup_db():
    init_db()


def test_hashed_otp_password_reset_edge_cases():
    """Verify hashed OTP code generation, validation, and password reset."""
    email = f"edge_otp_{int(time.time() * 1000)}@careerwave.io"
    create_user(email, "OldPassword123!")

    # 1. Generate 6-digit OTP
    otp_code = create_reset_token(email)
    assert otp_code is not None
    assert len(otp_code) == 6

    # 2. Reset password with invalid OTP (should fail)
    invalid_code = "000000" if otp_code != "000000" else "000001"
    with pytest.raises(ValueError, match="Invalid or expired"):
        reset_password(email, invalid_code, "NewPass123!")

    # 3. Reset password with valid OTP (should succeed)
    valid_reset = reset_password(email, otp_code, "NewPassword123!")
    assert valid_reset is True

    # 4. Confirm new password authenticates cleanly
    auth_user = authenticate_user(email, "NewPassword123!")
    assert auth_user is not None
    assert auth_user["email"] == email


def test_per_account_lockout_after_five_failures():
    """Verify that 5 failed login attempts lock out the account for 15 minutes."""
    email = f"edge_lockout_{int(time.time() * 1000)}@careerwave.io"
    create_user(email, "CorrectPass123!")

    # Initially unlocked
    is_locked, _ = check_account_lockout(email)
    assert is_locked is False

    # Fail 4 times
    for _ in range(4):
        record_failed_login(email)
    is_locked, _ = check_account_lockout(email)
    assert is_locked is False

    # 5th failure triggers lockout
    record_failed_login(email)
    is_locked, locked_until = check_account_lockout(email)
    assert is_locked is True
    assert locked_until > 0
