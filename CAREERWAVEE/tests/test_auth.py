"""
Unit tests for Auth, Password Hashing, Session Security, and Rate Limiting (database.py & routers/auth.py)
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
    get_user_by_token,
)
from routers.auth import _validate_password


@pytest.fixture(autouse=True)
def setup_test_database():
    """Ensure database schema is initialized before running tests."""
    init_db()


def test_password_validation_rules():
    """Verify strong password validation rules."""
    assert _validate_password("weak") is not None
    assert _validate_password("nouppercase1!") is not None
    assert _validate_password("NONUMBER!") is not None
    assert _validate_password("NOSPECIAL1") is not None
    assert _validate_password("ValidPassword123!") is None


def test_user_creation_and_authentication():
    """Verify password hashing with bcrypt and authentication matching."""
    email = f"pytest_auth_{int(time.time())}@example.com"
    pwd = "SecurePassword123!"

    user = create_user(email, pwd)
    assert user is not None
    assert user["email"] == email

    auth_user = authenticate_user(email, pwd)
    assert auth_user is not None
    assert auth_user["email"] == email

    with pytest.raises(ValueError):
        authenticate_user(email, "WrongPassword!")


def test_rate_limiting_and_account_lockout():
    """Verify that 5 failed login attempts lock out the account."""
    email = f"pytest_lockout_{int(time.time())}@example.com"
    create_user(email, "CorrectPass123!")

    # Initially unlocked
    is_locked, _ = check_account_lockout(email)
    assert is_locked is False

    # Perform 4 failed attempts
    for _ in range(4):
        record_failed_login(email)
    is_locked, _ = check_account_lockout(email)
    assert is_locked is False

    # 5th failed attempt triggers 15-min lockout
    record_failed_login(email)
    is_locked, _ = check_account_lockout(email)
    assert is_locked is True


def test_hashed_otp_reset_password_flow():
    """Verify hashed OTP password reset workflow."""
    email = f"pytest_otp_{int(time.time())}@example.com"
    create_user(email, "OldPassword123!")

    # Generate OTP (token)
    token = create_reset_token(email)
    assert token is not None
    assert len(token) == 6

    # Reset password with correct OTP
    success = reset_password(email, token, "NewPassword123!")
    assert success is True

    # Verify login with new password
    verified = authenticate_user(email, "NewPassword123!")
    assert verified is not None
