"""
Secure email-based password recovery workflow for CareerWave.
- Disabled by default unless CAREERWAVE_PASSWORD_RESET_ENABLED=true
- High-entropy secrets.token_urlsafe(32) tokens stored only as SHA-256 digests
- Generic non-enumerating responses and consistent rate limiting
- Atomic token consumption, password update, and multi-session revocation
"""

from __future__ import annotations

import hashlib
import html
import logging
import os
import re
import threading
import time
from typing import Callable, Optional

from database import (
    consume_password_reset_token,
    create_password_reset_record,
    get_user_by_email,
    invalidate_password_reset_record,
)
from services.email_service import (
    DisabledEmailProvider,
    EmailDeliveryDisabledError,
    EmailDeliveryError,
    EmailProvider,
    get_email_provider,
)

_logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
GENERIC_RECOVERY_ACK = (
    "If an eligible account is associated with this email address, "
    "password reset instructions will be sent."
)
RECOVERY_UNAVAILABLE_MSG = (
    "Password recovery is temporarily unavailable. Please contact the site administrator."
)

_rl_lock = threading.Lock()
_rl_buckets: dict[str, list[float]] = {}
_RL_MAX_KEYS = 4096


def _hash_identifier(value: str) -> str:
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()[:16]


def is_password_recovery_enabled() -> bool:
    return os.environ.get("CAREERWAVE_PASSWORD_RESET_ENABLED", "false").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def get_password_reset_ttl_seconds() -> int:
    raw = os.environ.get("PASSWORD_RESET_TTL_SECONDS", "900").strip()
    try:
        ttl = int(raw)
    except ValueError:
        ttl = 900
    return max(60, min(3600, ttl))


def get_public_base_url() -> str:
    base_url = os.environ.get("CAREERWAVE_PUBLIC_BASE_URL", "").strip().rstrip("/")
    env = (os.environ.get("CAREERWAVE_ENV") or os.environ.get("FLASK_ENV") or "development").strip().lower()
    if env == "production":
        if not base_url.startswith("https://"):
            raise RuntimeError(
                "CAREERWAVE_PUBLIC_BASE_URL must be an https:// origin in production."
            )
        return base_url
    return base_url or "http://127.0.0.1:5000"


def _check_rate_limit(bucket_key: str, max_requests: int, window_seconds: int) -> bool:
    now = time.monotonic()
    with _rl_lock:
        if len(_rl_buckets) > _RL_MAX_KEYS:
            cutoff = now - window_seconds
            stale = [k for k, ts in _rl_buckets.items() if not ts or ts[-1] <= cutoff]
            for k in stale:
                del _rl_buckets[k]
            if len(_rl_buckets) > _RL_MAX_KEYS:
                _rl_buckets.clear()
        history = [t for t in _rl_buckets.get(bucket_key, []) if now - t < window_seconds]
        if len(history) >= max_requests:
            _rl_buckets[bucket_key] = history
            return False
        history.append(now)
        _rl_buckets[bucket_key] = history
        return True


def clear_recovery_rate_limits() -> None:
    with _rl_lock:
        _rl_buckets.clear()


def build_reset_link(raw_token: str) -> str:
    base_url = get_public_base_url()
    return f"{base_url}/forgot_password.html?token={raw_token}"


def render_reset_email(reset_link: str, ttl_minutes: int) -> tuple[str, str, str]:
    subject = "CareerWave Password Reset Request"
    safe_link = html.escape(reset_link, quote=True)
    text_body = (
        "CareerWave Password Reset\n\n"
        "We received a request to reset the password for your CareerWave account.\n"
        f"Use the secure link below within {ttl_minutes} minutes to choose a new password:\n\n"
        f"{reset_link}\n\n"
        "If you did not request a password reset, you can safely ignore this email. "
        "Your password will remain unchanged.\n"
    )
    html_body = (
        "<!DOCTYPE html><html><body style=\"font-family:Arial,sans-serif;color:#111;line-height:1.5;\">"
        "<h2>CareerWave Password Reset</h2>"
        "<p>We received a request to reset the password for your CareerWave account.</p>"
        f"<p>This link expires in <strong>{int(ttl_minutes)} minutes</strong> and can only be used once:</p>"
        f"<p><a href=\"{safe_link}\" style=\"display:inline-block;padding:10px 18px;background:#00838f;"
        "color:#fff;text-decoration:none;border-radius:6px;font-weight:bold;\">Reset Password</a></p>"
        f"<p style=\"font-size:0.9em;color:#555;\">Or copy this URL into your browser:<br>{safe_link}</p>"
        "<p style=\"font-size:0.9em;color:#555;\">If you did not request a password reset, "
        "you can safely ignore this email.</p>"
        "</body></html>"
    )
    return subject, text_body, html_body


def request_password_reset(
    email: str,
    remote_ip: str = "",
    provider: Optional[EmailProvider] = None,
) -> tuple[dict, int]:
    """Process a forgot-password request without revealing account existence."""
    if not is_password_recovery_enabled():
        return {"success": False, "message": RECOVERY_UNAVAILABLE_MSG}, 503

    active_provider = provider if provider is not None else get_email_provider()
    if isinstance(active_provider, DisabledEmailProvider):
        return {"success": False, "message": RECOVERY_UNAVAILABLE_MSG}, 503

    email_norm = (email or "").strip().lower()
    if not email_norm or len(email_norm) > 254 or not _EMAIL_RE.match(email_norm):
        return {"success": False, "message": "Please provide a valid email address."}, 400

    ip_hash = _hash_identifier(remote_ip or "unknown")
    email_hash = _hash_identifier(email_norm)

    if not _check_rate_limit(f"rec_ip:{ip_hash}", max_requests=10, window_seconds=900):
        _logger.warning("[RECOVERY] Request throttled by IP hash=%s", ip_hash)
        return {"success": False, "message": "Too many recovery requests. Please try again later."}, 429

    if not _check_rate_limit(f"rec_acct:{email_hash}", max_requests=3, window_seconds=900):
        _logger.warning("[RECOVERY] Request throttled for account hash=%s", email_hash)
        return {"success": False, "message": "Too many recovery requests. Please try again later."}, 429

    _logger.info("[RECOVERY] Request accepted ip_hash=%s acct_hash=%s", ip_hash, email_hash)

    user = get_user_by_email(email_norm)
    if user:
        ttl_seconds = get_password_reset_ttl_seconds()
        ttl_minutes = max(1, round(ttl_seconds / 60))
        record_id = None
        try:
            record_id, raw_token = create_password_reset_record(
                user["id"],
                ttl_seconds=ttl_seconds,
                request_ip_hash=ip_hash,
            )
            reset_link = build_reset_link(raw_token)
            subject, text_body, html_body = render_reset_email(reset_link, ttl_minutes)
            _logger.info("[RECOVERY] Delivery attempted user_id=%s provider=%s", user["id"], active_provider.name)
            active_provider.send_email(user["email"], subject, text_body, html_body)
        except EmailDeliveryDisabledError:
            if record_id is not None:
                invalidate_password_reset_record(record_id)
            return {"success": False, "message": RECOVERY_UNAVAILABLE_MSG}, 503
        except EmailDeliveryError as exc:
            if record_id is not None:
                invalidate_password_reset_record(record_id)
            _logger.warning(
                "[RECOVERY] Delivery failed user_id=%s err=%s",
                user["id"],
                type(exc).__name__,
            )
        except Exception as exc:
            if record_id is not None:
                invalidate_password_reset_record(record_id)
            _logger.warning(
                "[RECOVERY] Unexpected recovery error user_id=%s err=%s",
                user["id"],
                type(exc).__name__,
            )

    return {"success": True, "message": GENERIC_RECOVERY_ACK}, 200


def complete_password_reset(
    raw_token: str,
    new_password: str,
    confirm_password: Optional[str] = None,
    remote_ip: str = "",
    password_validator: Optional[Callable[[str], Optional[str]]] = None,
) -> tuple[dict, int]:
    """Validate password, atomically consume reset token, and revoke all user sessions."""
    if not is_password_recovery_enabled():
        return {"success": False, "message": RECOVERY_UNAVAILABLE_MSG}, 503

    ip_hash = _hash_identifier(remote_ip or "unknown")
    if not _check_rate_limit(f"reset_ip:{ip_hash}", max_requests=10, window_seconds=900):
        _logger.warning("[RECOVERY] Reset submit throttled ip_hash=%s", ip_hash)
        return {"success": False, "message": "Too many reset attempts. Please try again later."}, 429

    token_clean = (raw_token or "").strip() if isinstance(raw_token, str) else ""
    if not token_clean or len(token_clean) < 16 or len(token_clean) > 256:
        _logger.warning("[RECOVERY] Invalid token format attempt ip_hash=%s", ip_hash)
        return {"success": False, "message": "Invalid or expired password reset token."}, 400

    if not isinstance(new_password, str) or not new_password:
        return {"success": False, "message": "New password is required."}, 400

    if confirm_password is not None and new_password != confirm_password:
        return {"success": False, "message": "Passwords do not match."}, 400

    if password_validator is not None:
        pwd_err = password_validator(new_password)
        if pwd_err:
            return {"success": False, "message": pwd_err}, 400

    try:
        user_id = consume_password_reset_token(token_clean, new_password)
    except ValueError:
        _logger.warning("[RECOVERY] Invalid or expired token attempt ip_hash=%s", ip_hash)
        return {"success": False, "message": "Invalid or expired password reset token."}, 400
    except Exception as exc:
        _logger.exception("[RECOVERY] Password reset transaction failed: %s", type(exc).__name__)
        return {"success": False, "message": "Unable to complete password reset."}, 500

    _logger.info("[RECOVERY] Password reset and session revocation completed user_id=%s", user_id)
    return {
        "success": True,
        "message": "Password has been reset successfully. Please log in with your new password.",
    }, 200
