import re
import time
import threading
import logging

from services.security import CSRF_COOKIE_NAME, issue_csrf_cookie
from services.task_manager import purge_owner_tasks
from services.email_service import get_email_provider
from services.password_recovery import request_password_reset, complete_password_reset

_logger = logging.getLogger(__name__)

from flask import Blueprint, request, jsonify, make_response, current_app
from database import (
    create_user, authenticate_user, get_user_by_token,
    invalidate_session, get_profile, update_profile,
    create_reset_token, reset_password, is_admin,
    promote_to_admin, demote_from_admin, get_all_users,
    get_user_stats, delete_user,
    check_account_lockout, record_failed_login, reset_failed_logins,
)

_PASSWORD_RE = re.compile(
    r'^(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]).{8,}$'
)

def _validate_password(password: str) -> str | None:
    """Return an error message string if the password is too weak, else None."""
    if not isinstance(password, str):
        return "Password must be a string"
    if len(password.encode("utf-8")) > 72:
        return "Password must be at most 72 UTF-8 bytes"
    if len(password) < 8:
        return 'Password must be at least 8 characters'
    if not re.search(r'[A-Z]', password):
        return 'Password must contain at least one uppercase letter'
    if not re.search(r'\d', password):
        return 'Password must contain at least one number'
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password):
        return 'Password must contain at least one special character (!@#$%^&* etc.)'
    return None


auth_bp = Blueprint('auth', __name__)

# ---------------------------------------------------------------------------
_rl_store: dict[str, list[float]] = {}  # key -> list of request timestamps
_rl_lock = threading.Lock()

_RATE_LIMITS = {
    "login":  (10, 60),   # 10 attempts per 60 s
    "signup": (5,  60),   # 5  attempts per 60 s
}


def _check_rate_limit(action: str) -> bool:
    """Return True if the request is allowed, False if it should be blocked."""
    max_calls, window = _RATE_LIMITS[action]
    ip = request.remote_addr or "unknown"
    key = f"{action}:{ip}"
    now = time.monotonic()
    with _rl_lock:
        timestamps = _rl_store.get(key, [])
        # Keep only timestamps within the sliding window
        timestamps = [t for t in timestamps if now - t < window]
        if len(timestamps) >= max_calls:
            _rl_store[key] = timestamps
            return False
        timestamps.append(now)
        _rl_store[key] = timestamps
        return True


def _get_request_token() -> str:
    """Extract session token from cookie first, falling back to Authorization header."""
    token = request.cookies.get("session_token", "")
    if not token:
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else auth
    return token


def _get_current_user():
    """Extract and validate session token from cookie or Authorization header."""
    token = _get_request_token()
    return get_user_by_token(token)


@auth_bp.route('/signup', methods=['POST'])
def signup():
    """Register a new student account."""
    if not _check_rate_limit("signup"):
        return jsonify({'success': False, 'message': 'Too many requests. Please wait.'}), 429
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip()
    password = data.get('password') or ''
    full_name = (data.get('full_name') or '').strip()

    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password required'}), 400
    pw_error = _validate_password(password)
    if pw_error:
        return jsonify({'success': False, 'message': pw_error}), 400

    try:
        user = create_user(email, password)
    except ValueError:
        return jsonify({
            'success': False,
            'message': 'Unable to complete registration. Please check your details or sign in.'
        }), 400

    # If a name was provided at signup, save it to profile
    if full_name:
        update_profile(user['id'], {'full_name': full_name})

    # Auto-login: issue a session token (cookie-first; token only returned to explicit API clients)
    auth_result = authenticate_user(email, password)
    body = {
        'success': True,
        'message': 'Account created successfully',
        'email': auth_result['email'],
    }
    if request.headers.get("X-API-Client") == "1":
        body['token'] = auth_result['token']

    resp = make_response(jsonify(body), 201)
    is_secure = request.is_secure or current_app.config["SESSION_COOKIE_SECURE"]
    resp.set_cookie(
        "session_token",
        auth_result['token'],
        httponly=True,
        secure=is_secure,
        samesite="Lax",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    issue_csrf_cookie(resp, secure=is_secure)
    return resp


@auth_bp.route('/login', methods=['POST'])
def login():
    """Validate credentials and issue a session token."""
    if not _check_rate_limit("login"):
        return jsonify({'success': False, 'message': 'Too many requests. Please wait.'}), 429
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip()
    password = data.get('password') or ''

    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password required'}), 400

    # Per-account lockout check
    is_locked, mins_rem = check_account_lockout(email)
    if is_locked:
        _logger.warning("SECURITY LOCKOUT: Blocked login attempt for locked account %s", email)
        return jsonify({
            'success': False,
            'message': f'Account locked due to 5 failed login attempts. Please try again in {mins_rem} minutes.'
        }), 429

    try:
        result = authenticate_user(email, password)
        reset_failed_logins(email)
    except ValueError:
        newly_locked = record_failed_login(email)
        _logger.warning("SECURITY ALERT: Failed login attempt for account %s (IP: %s)", email, request.remote_addr or 'unknown')
        if newly_locked:
            _logger.warning("SECURITY LOCKOUT TRIGGERED: Account %s locked after 5 failed attempts", email)
            return jsonify({
                'success': False,
                'message': 'Account locked due to 5 consecutive failed login attempts. Please try again after 15 minutes.'
            }), 429
        return jsonify({'success': False, 'message': 'Invalid email or password'}), 401

    body = {
        'success': True,
        'message': 'Login successful',
        'email': result['email'],
    }
    if request.headers.get("X-API-Client") == "1":
        body['token'] = result['token']

    resp = make_response(jsonify(body), 200)
    is_secure = request.is_secure or current_app.config["SESSION_COOKIE_SECURE"]
    resp.set_cookie(
        "session_token",
        result['token'],
        httponly=True,
        secure=is_secure,
        samesite="Lax",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    issue_csrf_cookie(resp, secure=is_secure)
    return resp


@auth_bp.route('/csrf-token', methods=['GET'])
def csrf_token():
    """Issue or refresh the CSRF cookie for browser clients."""
    resp = make_response(jsonify({'success': True}), 200)
    is_secure = request.is_secure or current_app.config["SESSION_COOKIE_SECURE"]
    tok = issue_csrf_cookie(resp, secure=is_secure)
    resp.set_data(jsonify({'success': True, 'csrf_token': tok}).get_data())
    return resp


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Invalidate the session token and clear httpOnly cookie."""
    token = _get_request_token()
    if token:
        invalidate_session(token)
    resp = make_response(jsonify({'success': True, 'message': 'Logged out'}), 200)
    resp.delete_cookie("session_token", path="/")
    resp.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return resp


@auth_bp.route('/me', methods=['GET'])
def me():
    """Get current user info + profile (requires valid token)."""
    user = _get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    profile = get_profile(user['id'])
    return jsonify({
        'success': True,
        'email': user['email'],
        'is_admin': user.get('is_admin', False),
        'profile': profile,
    }), 200


@auth_bp.route('/profile', methods=['GET', 'PUT'])
def profile():
    """GET or UPDATE student profile (requires valid token)."""
    user = _get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401

    if request.method == 'GET':
        prof = get_profile(user['id'])
        return jsonify({'success': True, 'email': user['email'], 'profile': prof}), 200

    # PUT — update profile
    data = request.get_json(silent=True) or {}
    try:
        prof = update_profile(user['id'], data)
    except ValueError as e:
        return jsonify({'success': False, 'message': str(e)}), 400
    return jsonify({'success': True, 'message': 'Profile updated', 'profile': prof}), 200


@auth_bp.route('/delete-account', methods=['DELETE'])
def delete_account():
    """Self-service account deletion: deletes current user and all personal data."""
    user = _get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401

    user_id = user['id']
    _logger.info("[PRIVACY] User requested self-service account deletion: ID %s", user_id)
    purge_owner_tasks(user_id)
    success = delete_user(user_id)
    if not success:
        return jsonify({'success': False, 'message': 'Account deletion failed'}), 500

    resp = make_response(jsonify({'success': True, 'message': 'Account and all associated personal data deleted'}), 200)
    resp.delete_cookie("session_token", path="/")
    resp.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return resp


@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    """Initiate email-based password recovery (disabled by default)."""
    data = request.get_json(silent=True) or {}
    email = data.get('email') if isinstance(data, dict) else ''
    provider = get_email_provider(current_app)
    body, status = request_password_reset(
        email=email or '',
        remote_ip=request.remote_addr or 'unknown',
        provider=provider,
    )
    resp = make_response(jsonify(body), status)
    resp.headers['Cache-Control'] = 'no-store, private'
    return resp


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password_route():
    """Complete password reset using a high-entropy single-use token."""
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    token = data.get('token') or data.get('code') or ''
    new_password = data.get('new_password') or ''
    confirm_password = data.get('confirm_password')
    body, status = complete_password_reset(
        raw_token=token,
        new_password=new_password,
        confirm_password=confirm_password,
        remote_ip=request.remote_addr or 'unknown',
        password_validator=_validate_password,
    )
    resp = make_response(jsonify(body), status)
    resp.headers['Cache-Control'] = 'no-store, private'
    return resp


@auth_bp.route('/health', methods=['GET'])
def health():
    """Check auth service health."""
    return jsonify({'status': 'Auth service running (SQLite + bcrypt)'}), 200


@auth_bp.route('/admin-check', methods=['GET'])
def admin_check():
    """Check if the current user is an admin."""
    user = _get_current_user()
    if not user:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    if not user.get('is_admin'):
        return jsonify({'success': False, 'message': 'Not an admin'}), 403
    return jsonify({'success': True, 'is_admin': True, 'email': user['email']}), 200


def _require_admin():
    """Helper: returns user dict if admin, or (error_response, status_code)."""
    user = _get_current_user()
    if not user:
        return None, (jsonify({'success': False, 'message': 'Not authenticated'}), 401)
    if not user.get('is_admin'):
        return None, (jsonify({'success': False, 'message': 'Not an admin'}), 403)
    return user, None


@auth_bp.route('/admin/stats', methods=['GET'])
def admin_stats():
    """Return aggregate stats for admin dashboard."""
    user, err = _require_admin()
    if err:
        return err
    stats = get_user_stats()
    return jsonify({'success': True, **stats}), 200


@auth_bp.route('/admin/users', methods=['GET'])
def admin_users():
    """Return list of all users for admin dashboard."""
    user, err = _require_admin()
    if err:
        return err
    users = get_all_users()
    return jsonify({'success': True, 'users': users}), 200


@auth_bp.route('/admin/promote', methods=['POST'])
def admin_promote():
    """Promote a user to admin."""
    user, err = _require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip()
    if not email:
        return jsonify({'success': False, 'message': 'Email is required'}), 400
    ok = promote_to_admin(email)
    if ok:
        return jsonify({'success': True, 'message': f'{email} promoted to admin'}), 200
    return jsonify({'success': False, 'message': 'User not found'}), 404


@auth_bp.route('/admin/demote', methods=['POST'])
def admin_demote():
    """Remove admin privileges from a user."""
    user, err = _require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip()
    if not email:
        return jsonify({'success': False, 'message': 'Email is required'}), 400
    # Prevent self-demotion
    if email.lower() == user['email'].lower():
        return jsonify({'success': False, 'message': 'Cannot remove your own admin access'}), 400
    ok = demote_from_admin(email)
    if ok:
        return jsonify({'success': True, 'message': f'{email} demoted from admin'}), 200
    return jsonify({'success': False, 'message': 'User not found'}), 404


@auth_bp.route('/admin/delete-user', methods=['POST'])
def admin_delete_user():
    """Delete a user account (admin action)."""
    user, err = _require_admin()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    user_id = data.get('user_id')
    if not user_id:
        return jsonify({'success': False, 'message': 'user_id is required'}), 400
    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        return jsonify({'success': False, 'message': 'Invalid user_id'}), 400
    # Prevent self-deletion
    if user_id == user['id']:
        return jsonify({'success': False, 'message': 'Cannot delete your own account'}), 400
    ok = delete_user(user_id)
    if ok:
        return jsonify({'success': True, 'message': 'User deleted'}), 200
    return jsonify({'success': False, 'message': 'User not found'}), 404
