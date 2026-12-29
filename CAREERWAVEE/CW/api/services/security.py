"""Centralized application security, session, CSRF, authorization, and header helpers."""

from __future__ import annotations

from datetime import timedelta
from functools import wraps
import hmac
import os
import secrets
from typing import Callable

from flask import Response, g, jsonify, request

from database import get_user_by_token

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
_STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_CSRF_EXEMPT_PATHS = frozenset({"/api/auth/login", "/api/auth/signup"})
_PRIVATE_CACHE_PREFIXES = ("/api/", "/recommend", "/download/pdf", "/counselor/", "/fit-score/", "/resume/")


def is_production_env() -> bool:
    env = (os.getenv("CAREERWAVE_ENV") or os.getenv("FLASK_ENV") or "").strip().lower()
    return env == "production" or os.getenv("RENDER", "").strip().lower() == "true"


def configure_app_security(flask_app) -> None:
    """Configure SECRET_KEY and secure cookie defaults without hardcoding secrets."""
    secret = (os.getenv("CAREERWAVE_SECRET_KEY") or os.getenv("SECRET_KEY") or "").strip()
    if is_production_env():
        if len(secret) < 32:
            raise RuntimeError(
                "CAREERWAVE_SECRET_KEY (or SECRET_KEY) must be configured with at least 32 characters in production."
            )
    elif not secret:
        # Ephemeral process-local secret for local dev and isolated tests only.
        secret = secrets.token_hex(32)

    flask_app.config["SECRET_KEY"] = secret
    flask_app.config["SESSION_COOKIE_HTTPONLY"] = True
    flask_app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    flask_app.config["SESSION_COOKIE_SECURE"] = (
        os.getenv("CAREERWAVE_SECURE_COOKIES", "").strip().lower() == "true"
    )
    flask_app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)


def extract_session_token() -> str:
    """Extract session token from httpOnly cookie first, then Authorization Bearer header."""
    token = request.cookies.get("session_token", "")
    if not token:
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else ""
    return token


def get_authenticated_user() -> dict | None:
    """Validate and cache the authenticated user on flask.g for the current request."""
    if hasattr(g, "_cw_auth_checked"):
        return getattr(g, "_cw_user", None)
    token = extract_session_token()
    user = get_user_by_token(token) if token else None
    g._cw_auth_checked = True
    g._cw_user = user
    return user


def require_auth(fn: Callable) -> Callable:
    """Decorator enforcing valid authenticated session."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_authenticated_user()
        if not user:
            return jsonify({"error": "Authentication required"}), 401
        return fn(*args, **kwargs)
    return wrapper


def require_admin(fn: Callable) -> Callable:
    """Decorator enforcing authenticated admin role."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_authenticated_user()
        if not user:
            return jsonify({"error": "Authentication required"}), 401
        if not user.get("is_admin"):
            return jsonify({"error": "Admin access required"}), 403
        return fn(*args, **kwargs)
    return wrapper


def enforce_csrf_before_request():
    """Enforce double-submit CSRF token on cookie-authenticated state-changing requests."""
    if request.method not in _STATE_CHANGING_METHODS:
        return None
    if request.path in _CSRF_EXEMPT_PATHS:
        return None
    # Enforce CSRF when a browser session cookie is used, or when a csrf_token
    # cookie is present on password-recovery mutations.
    has_session_cookie = bool(request.cookies.get("session_token"))
    is_recovery_mutation = request.path in ("/api/auth/forgot-password", "/api/auth/reset-password")
    has_csrf_cookie = bool(request.cookies.get(CSRF_COOKIE_NAME))
    if not has_session_cookie and not (is_recovery_mutation and has_csrf_cookie):
        return None

    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_csrf = request.headers.get(CSRF_HEADER_NAME, "")
    if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
        return jsonify({"error": "CSRF token missing or invalid"}), 403
    return None


def issue_csrf_cookie(response: Response, *, secure: bool = False) -> str:
    """Ensure a SameSite=Lax readable CSRF cookie is set for JS fetch clients."""
    token = request.cookies.get(CSRF_COOKIE_NAME) or secrets.token_urlsafe(32)
    response.set_cookie(
        CSRF_COOKIE_NAME,
        token,
        httponly=False,
        secure=secure,
        samesite="Lax",
        path="/",
        max_age=7 * 24 * 60 * 60,
    )
    return token


def apply_security_headers(response: Response, *, secure_cookies: bool = False) -> Response:
    """Attach standard browser security headers and private cache-control."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    is_recovery_route = request.path in (
        "/forgot_password.html",
        "/api/auth/forgot-password",
        "/api/auth/reset-password",
    )
    if is_recovery_route:
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store, private"
    else:
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if any(request.path.startswith(p) for p in _PRIVATE_CACHE_PREFIXES):
            response.headers["Cache-Control"] = "no-store, private"

    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")

    if secure_cookies and request.is_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

    if request.method == "GET" and not request.cookies.get(CSRF_COOKIE_NAME) and request.path in ("/", "/index.html", "/login.html", "/signup.html", "/forgot_password.html"):
        issue_csrf_cookie(response, secure=secure_cookies or request.is_secure)

    return response
