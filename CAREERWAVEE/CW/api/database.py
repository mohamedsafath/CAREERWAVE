"""
Secure SQLite database for CareerWave.
- Users table: email + bcrypt-hashed password + session tokens
- Profiles table: student details (name, 10th/12th marks, favorite subject, etc.)
The DB file is stored locally and should NEVER be committed to git.
"""

from contextlib import contextmanager
import hashlib
import json
import os
import sqlite3
import logging
import secrets
from pathlib import Path

_logger = logging.getLogger(__name__)

import bcrypt

DB_PATH = Path(os.environ.get(
    "CAREERWAVE_DB_PATH", str(Path(__file__).resolve().parent / "careerwave.db")
)).expanduser().resolve()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _get_db_timeout() -> float:
    try:
        return max(1.0, float(os.environ.get("CAREERWAVE_DB_TIMEOUT_SECONDS", "15.0")))
    except ValueError:
        return 15.0


def get_db():
    """Get a configured SQLite database connection with WAL, foreign keys, and busy timeout."""
    timeout_s = _get_db_timeout()
    conn = sqlite3.connect(str(DB_PATH), timeout=timeout_s)
    conn.row_factory = sqlite3.Row
    conn.execute(f"PRAGMA busy_timeout={int(timeout_s * 1000)}")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def db_connection():
    """Context manager that guarantees rollback on error and connection closure."""
    conn = get_db()
    try:
        yield conn
    except Exception:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def init_db():
    """Create tables if they don't exist."""
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            email               TEXT    UNIQUE NOT NULL COLLATE NOCASE,
            password            TEXT    NOT NULL,
            session_token       TEXT    UNIQUE,
            session_expires_at  TEXT,
            reset_token         TEXT,
            reset_token_expiry  TEXT,
            created_at          TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS profiles (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id           INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            full_name         TEXT    DEFAULT '',
            phone             TEXT    DEFAULT '',
            marks_10th        REAL    DEFAULT 0,
            marks_12th        REAL    DEFAULT 0,
            favorite_subject  TEXT    DEFAULT '',
            interests         TEXT    DEFAULT '',
            skills            TEXT    DEFAULT '',
            achievements      TEXT    DEFAULT '',
            career_goal       TEXT    DEFAULT '',
            last_career       TEXT    DEFAULT '',
            updated_at        TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS counselor_history (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role       TEXT    NOT NULL CHECK(role IN ('user','assistant')),
            content    TEXT    NOT NULL,
            created_at TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS recommendation_feedback (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id          INTEGER REFERENCES users(id) ON DELETE SET NULL,
            category         TEXT,
            career           TEXT,
            rating           INTEGER CHECK(rating IN (1,-1)),
            feature_snapshot TEXT,
            created_at       TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS otp_codes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            email       TEXT NOT NULL COLLATE NOCASE,
            otp_hash    TEXT NOT NULL,
            expires_at  TEXT NOT NULL,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS failed_logins (
            email         TEXT PRIMARY KEY COLLATE NOCASE,
            attempts      INTEGER DEFAULT 0,
            locked_until  TEXT
        );

        CREATE TABLE IF NOT EXISTS guardrail_events (
            id                    INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id               INTEGER,
            category              TEXT NOT NULL,
            raw_prediction        TEXT NOT NULL,
            overridden_prediction TEXT NOT NULL,
            reason                TEXT NOT NULL,
            created_at            TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS dashboard_snapshots (
            snapshot_key  TEXT PRIMARY KEY,
            snapshot_json TEXT NOT NULL,
            created_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS user_sessions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_digest TEXT    UNIQUE NOT NULL,
            created_at   TEXT    DEFAULT (datetime('now')),
            expires_at   TEXT    NOT NULL,
            revoked_at   TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);
        CREATE INDEX IF NOT EXISTS idx_user_sessions_expires ON user_sessions(expires_at);

        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_digest    TEXT    UNIQUE NOT NULL,
            created_at      TEXT    DEFAULT (datetime('now')),
            expires_at      TEXT    NOT NULL,
            consumed_at     TEXT,
            invalidated_at  TEXT,
            request_ip_hash TEXT    DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_prt_user_id ON password_reset_tokens(user_id);
        CREATE INDEX IF NOT EXISTS idx_prt_expires_at ON password_reset_tokens(expires_at);
        CREATE INDEX IF NOT EXISTS idx_user_sessions_active ON user_sessions(user_id, revoked_at, expires_at);
        CREATE INDEX IF NOT EXISTS idx_counselor_history_user_id ON counselor_history(user_id);
        CREATE INDEX IF NOT EXISTS idx_recommendation_feedback_user_id ON recommendation_feedback(user_id);
        CREATE INDEX IF NOT EXISTS idx_otp_codes_email ON otp_codes(email);
        CREATE INDEX IF NOT EXISTS idx_guardrail_events_created_at ON guardrail_events(created_at);
    """)
    conn.commit()
    # Add columns if missing (for existing databases)
    for col, col_type in [
        ("reset_token", "TEXT"),
        ("reset_token_expiry", "TEXT"),
        ("is_admin", "INTEGER DEFAULT 0"),
        ("session_expires_at", "TEXT"),
    ]:
        try:
            conn.execute(f"ALTER TABLE users ADD COLUMN {col} {col_type}")
        except sqlite3.OperationalError:
            pass
    for col, col_type in [
        ("last_career", "TEXT DEFAULT ''"),
    ]:
        try:
            conn.execute(f"ALTER TABLE profiles ADD COLUMN {col} {col_type}")
        except sqlite3.OperationalError:
            pass
    try:
        conn.execute("ALTER TABLE recommendation_feedback ADD COLUMN feature_snapshot TEXT")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()


# ─── Password helpers ───

def hash_password(password: str) -> str:
    """Hash a password with bcrypt (auto-salted)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def check_password(password: str, hashed: str) -> bool:
    """Verify a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# ─── Session token helpers ───

SESSION_TTL_DAYS = 7

def _hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session_token(user_id: int) -> str:
    """Generate a cryptographically secure session token; store only its SHA-256 digest."""
    token = secrets.token_hex(32)
    digest = _hash_session_token(token)
    conn = get_db()
    conn.execute(
        "INSERT INTO user_sessions (user_id, token_digest, expires_at) VALUES (?, ?, datetime('now', '+7 days'))",
        (user_id, digest),
    )
    conn.execute(
        "UPDATE users SET session_token = ?, session_expires_at = datetime('now', '+7 days') WHERE id = ?",
        (digest, user_id),
    )
    conn.commit()
    conn.close()
    return token


def get_user_by_token(token: str):
    """Look up a user by their session token digest, checking expiry and revocation. Returns dict or None."""
    if not token:
        return None
    digest = _hash_session_token(token)
    conn = get_db()

    # Check multi-session table first
    sess = conn.execute(
        """
        SELECT u.id, u.email, u.is_admin, s.expires_at, s.revoked_at
        FROM user_sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token_digest = ?
        """,
        (digest,),
    ).fetchone()
    if sess:
        if sess["revoked_at"] is not None:
            conn.close()
            return None
        expired = conn.execute("SELECT datetime('now') > ? AS expired", (sess["expires_at"],)).fetchone()
        if expired and expired["expired"]:
            conn.execute("UPDATE user_sessions SET revoked_at = datetime('now') WHERE token_digest = ?", (digest,))
            conn.commit()
            conn.close()
            return None
        conn.close()
        return {"id": sess["id"], "email": sess["email"], "is_admin": bool(sess["is_admin"])}

    # Legacy single-column fallback
    row = conn.execute(
        "SELECT id, email, is_admin, session_expires_at FROM users WHERE session_token = ?",
        (digest,),
    ).fetchone()
    if not row:
        conn.close()
        return None
    if row["session_expires_at"]:
        expired = conn.execute(
            "SELECT datetime('now') > ? AS expired", (row["session_expires_at"],)
        ).fetchone()
        if expired and expired["expired"]:
            conn.execute("UPDATE users SET session_token = NULL, session_expires_at = NULL WHERE id = ?", (row["id"],))
            conn.commit()
            conn.close()
            return None
    conn.close()
    return {"id": row["id"], "email": row["email"], "is_admin": bool(row["is_admin"])}


def promote_to_admin(email: str) -> bool:
    """Promote a user to admin by email. Returns True on success."""
    conn = get_db()
    cur = conn.execute("UPDATE users SET is_admin = 1 WHERE email = ?", (email.lower().strip(),))
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    return changed


def is_admin(user_id: int) -> bool:
    """Check if a user is admin."""
    conn = get_db()
    row = conn.execute("SELECT is_admin FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return bool(row and row["is_admin"])


def demote_from_admin(email: str) -> bool:
    """Remove admin privileges from a user. Returns True on success."""
    conn = get_db()
    cur = conn.execute("UPDATE users SET is_admin = 0 WHERE email = ?", (email.lower().strip(),))
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    return changed


def get_all_users() -> list:
    """Return all users with profile info for admin dashboard."""
    import re as _re
    _TAG = _re.compile(r"<[^>]+>")
    def _strip(v): return _TAG.sub("", v).strip() if isinstance(v, str) else v

    conn = get_db()
    rows = conn.execute("""
        SELECT u.id, u.email, u.is_admin, u.created_at,
               p.full_name, p.phone, p.marks_10th, p.marks_12th,
               p.favorite_subject, p.career_goal
        FROM users u
        LEFT JOIN profiles p ON p.user_id = u.id
        ORDER BY u.created_at DESC
    """).fetchall()
    conn.close()
    return [
        {
            "id": r["id"],
            "email": r["email"],
            "is_admin": bool(r["is_admin"]),
            "created_at": r["created_at"] or "",
            "full_name": _strip(r["full_name"] or ""),
            "phone": _strip(r["phone"] or ""),
            "marks_10th": r["marks_10th"] or 0,
            "marks_12th": r["marks_12th"] or 0,
            "favorite_subject": _strip(r["favorite_subject"] or ""),
            "career_goal": _strip(r["career_goal"] or ""),
        }
        for r in rows
    ]


def get_user_stats() -> dict:
    """Return aggregate stats for admin dashboard."""
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    admins = conn.execute("SELECT COUNT(*) AS c FROM users WHERE is_admin = 1").fetchone()["c"]
    recent = conn.execute(
        "SELECT COUNT(*) AS c FROM users WHERE created_at >= datetime('now', '-7 days')"
    ).fetchone()["c"]
    profiles_filled = conn.execute(
        "SELECT COUNT(*) AS c FROM profiles WHERE full_name != '' AND full_name IS NOT NULL"
    ).fetchone()["c"]
    conn.close()
    return {
        "total_users": total,
        "total_admins": admins,
        "recent_signups_7d": recent,
        "profiles_completed": profiles_filled,
    }


def delete_user(user_id: int) -> bool:
    """Atomic cascading deletion of a user and all associated personal data across all database tables."""
    conn = get_db()
    # Fetch user email for email-keyed tables
    user_row = conn.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
    email = user_row["email"] if user_row else None

    # Cascade delete across all tables
    conn.execute("DELETE FROM profiles WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM recommendation_feedback WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM counselor_history WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM guardrail_events WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM user_sessions WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM password_reset_tokens WHERE user_id = ?", (user_id,))
    
    if email:
        conn.execute("DELETE FROM otp_codes WHERE email = ?", (email,))
        conn.execute("DELETE FROM failed_logins WHERE email = ?", (email,))

    cur = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    return changed


def invalidate_session(token: str):
    """Revoke a session token digest and clear legacy column (logout)."""
    if not token:
        return
    digest = _hash_session_token(token)
    conn = get_db()
    conn.execute(
        "UPDATE user_sessions SET revoked_at = datetime('now') WHERE token_digest = ? AND revoked_at IS NULL",
        (digest,),
    )
    conn.execute(
        "UPDATE users SET session_token = NULL, session_expires_at = NULL WHERE session_token = ?",
        (digest,),
    )
    conn.commit()
    conn.close()


def revoke_all_user_sessions(user_id: int):
    """Revoke all active sessions (multi-session and legacy) for a user."""
    conn = get_db()
    conn.execute(
        "UPDATE user_sessions SET revoked_at = datetime('now') WHERE user_id = ? AND revoked_at IS NULL",
        (user_id,),
    )
    conn.execute(
        "UPDATE users SET session_token = NULL, session_expires_at = NULL WHERE id = ?",
        (user_id,),
    )
    conn.commit()
    conn.close()


def get_user_by_email(email: str) -> dict | None:
    """Look up user id and normalized email by email address."""
    if not email:
        return None
    conn = get_db()
    row = conn.execute(
        "SELECT id, email, is_admin FROM users WHERE email = ?",
        (email.lower().strip(),),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return {"id": row["id"], "email": row["email"], "is_admin": bool(row["is_admin"])}


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_password_reset_record(user_id: int, ttl_seconds: int = 900, request_ip_hash: str = "") -> tuple[int, str]:
    """Create a high-entropy single-use password reset token, storing only its SHA-256 digest."""
    ttl = max(60, min(3600, int(ttl_seconds)))
    raw_token = secrets.token_urlsafe(32)
    digest = _hash_reset_token(raw_token)
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "DELETE FROM password_reset_tokens WHERE expires_at <= datetime('now') AND consumed_at IS NULL"
        )
        conn.execute(
            """
            UPDATE password_reset_tokens
            SET invalidated_at = datetime('now')
            WHERE user_id = ? AND consumed_at IS NULL AND invalidated_at IS NULL
            """,
            (user_id,),
        )
        cur = conn.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token_digest, expires_at, request_ip_hash)
            VALUES (?, ?, datetime('now', '+' || ? || ' seconds'), ?)
            """,
            (user_id, digest, ttl, request_ip_hash[:64]),
        )
        record_id = cur.lastrowid
        conn.commit()
        return record_id, raw_token
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def invalidate_password_reset_record(record_id: int) -> None:
    """Invalidate a reset token record (e.g., when email delivery fails)."""
    conn = get_db()
    try:
        conn.execute(
            "UPDATE password_reset_tokens SET invalidated_at = datetime('now') WHERE id = ? AND consumed_at IS NULL",
            (record_id,),
        )
        conn.commit()
    finally:
        conn.close()


def consume_password_reset_token(raw_token: str, new_password: str) -> int:
    """
    Atomically verify and consume a password reset token, update the user's password,
    invalidate any remaining reset tokens, and revoke all authenticated sessions.
    Returns user_id on success or raises ValueError.
    """
    if not raw_token or not isinstance(raw_token, str):
        raise ValueError("Invalid or expired password reset token")
    digest = _hash_reset_token(raw_token.strip())
    new_hash = hash_password(new_password)
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT id, user_id
            FROM password_reset_tokens
            WHERE token_digest = ?
              AND consumed_at IS NULL
              AND invalidated_at IS NULL
              AND expires_at > datetime('now')
            """,
            (digest,),
        ).fetchone()
        if not row:
            conn.rollback()
            raise ValueError("Invalid or expired password reset token")

        cur = conn.execute(
            """
            UPDATE password_reset_tokens
            SET consumed_at = datetime('now')
            WHERE id = ? AND consumed_at IS NULL AND invalidated_at IS NULL
            """,
            (row["id"],),
        )
        if cur.rowcount != 1:
            conn.rollback()
            raise ValueError("Invalid or expired password reset token")

        user_id = row["user_id"]
        user_cur = conn.execute(
            """
            UPDATE users
            SET password = ?, reset_token = NULL, reset_token_expiry = NULL,
                session_token = NULL, session_expires_at = NULL
            WHERE id = ?
            """,
            (new_hash, user_id),
        )
        if user_cur.rowcount != 1:
            conn.rollback()
            raise ValueError("User account unavailable")

        conn.execute(
            """
            UPDATE password_reset_tokens
            SET invalidated_at = datetime('now')
            WHERE user_id = ? AND id != ? AND consumed_at IS NULL AND invalidated_at IS NULL
            """,
            (user_id, row["id"]),
        )
        conn.execute(
            "UPDATE user_sessions SET revoked_at = datetime('now') WHERE user_id = ? AND revoked_at IS NULL",
            (user_id,),
        )
        conn.commit()
        return user_id
    except ValueError:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ─── Password reset helpers ───

def create_reset_token(email: str) -> str:
    """Generate a 6-character reset code valid for 15 minutes, hash it before storing. Returns code or raises ValueError."""
    conn = get_db()
    email_clean = email.lower().strip()
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email_clean,)).fetchone()
    if not row:
        conn.close()
        raise ValueError("Email not found")
    code = secrets.token_hex(3).upper()[:6]  # 6 hex chars
    otp_hash = hash_password(code)
    # Clean up expired OTPs
    conn.execute("DELETE FROM otp_codes WHERE expires_at <= datetime('now')")
    # Insert hashed OTP into dedicated otp_codes table
    conn.execute(
        "INSERT INTO otp_codes (email, otp_hash, expires_at) VALUES (?, ?, datetime('now', '+15 minutes'))",
        (email_clean, otp_hash),
    )
    # Update legacy column for backwards compatibility
    conn.execute(
        "UPDATE users SET reset_token = ?, reset_token_expiry = datetime('now', '+15 minutes') WHERE id = ?",
        (otp_hash, row["id"]),
    )
    conn.commit()
    conn.close()
    return code


def reset_password(email: str, token: str, new_password: str) -> bool:
    """Verify reset token against hashed OTPs and set new password. Returns True or raises ValueError."""
    conn = get_db()
    email_clean = email.lower().strip()
    token_clean = token.upper().strip()

    # Query unexpired OTPs from otp_codes table
    rows = conn.execute(
        "SELECT id, otp_hash FROM otp_codes WHERE email = ? AND expires_at > datetime('now') ORDER BY id DESC",
        (email_clean,),
    ).fetchall()

    verified = False
    if rows:
        for r in rows:
            if check_password(token_clean, r["otp_hash"]):
                verified = True
                break

    # Fallback check on users table
    if not verified:
        user_row = conn.execute(
            "SELECT id, reset_token, reset_token_expiry FROM users WHERE email = ?",
            (email_clean,),
        ).fetchone()
        if user_row and user_row["reset_token"]:
            expired = conn.execute(
                "SELECT datetime('now') > ? AS expired", (user_row["reset_token_expiry"],)
            ).fetchone()
            if not (expired and expired["expired"]):
                if check_password(token_clean, user_row["reset_token"]) or user_row["reset_token"] == token_clean:
                    verified = True

    if not verified:
        conn.close()
        raise ValueError("Invalid or expired reset code")

    user_row = conn.execute("SELECT id FROM users WHERE email = ?", (email_clean,)).fetchone()
    if user_row:
        conn.execute(
            "UPDATE users SET password = ?, reset_token = NULL, reset_token_expiry = NULL, session_token = NULL WHERE id = ?",
            (hash_password(new_password), user_row["id"]),
        )
        conn.execute("DELETE FROM otp_codes WHERE email = ?", (email_clean,))
        conn.commit()
    conn.close()
    return True


# ─── Per-Account Rate Limiting & Lockout Helpers ───

def check_account_lockout(email: str) -> tuple[bool, int]:
    """Check if an email is currently locked due to >= 5 failed login attempts. Returns (is_locked, minutes_remaining)."""
    conn = get_db()
    email_clean = email.lower().strip()
    row = conn.execute("SELECT attempts, locked_until FROM failed_logins WHERE email = ?", (email_clean,)).fetchone()
    if not row or not row["locked_until"]:
        conn.close()
        return False, 0

    check = conn.execute(
        "SELECT datetime('now') < ? AS is_locked, CAST((strftime('%s', ?) - strftime('%s', 'now')) / 60 AS INTEGER) + 1 AS mins_rem",
        (row["locked_until"], row["locked_until"]),
    ).fetchone()
    conn.close()
    if check and check["is_locked"]:
        return True, max(1, check["mins_rem"] or 15)
    return False, 0


def record_failed_login(email: str) -> bool:
    """Record a failed login attempt for email. Locks account for 15 minutes on 5th failure. Returns True if newly locked."""
    conn = get_db()
    email_clean = email.lower().strip()
    row = conn.execute("SELECT attempts FROM failed_logins WHERE email = ?", (email_clean,)).fetchone()
    attempts = (row["attempts"] if row else 0) + 1
    newly_locked = False
    if attempts >= 5:
        conn.execute(
            "INSERT OR REPLACE INTO failed_logins (email, attempts, locked_until) VALUES (?, ?, datetime('now', '+15 minutes'))",
            (email_clean, attempts),
        )
        newly_locked = True
    else:
        conn.execute(
            "INSERT OR REPLACE INTO failed_logins (email, attempts, locked_until) VALUES (?, ?, NULL)",
            (email_clean, attempts),
        )
    conn.commit()
    conn.close()
    return newly_locked


def reset_failed_logins(email: str):
    """Clear failed login attempt counter for email upon successful login."""
    conn = get_db()
    conn.execute("DELETE FROM failed_logins WHERE email = ?", (email.lower().strip(),))
    conn.commit()
    conn.close()


# ─── User CRUD ───

def create_user(email: str, password: str) -> dict:
    """Register a new user. Returns {"id", "email"} or raises ValueError."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (email, password) VALUES (?, ?)",
            (email.lower().strip(), hash_password(password)),
        )
        conn.commit()
        user_id = cur.lastrowid
        # Create an empty profile row
        conn.execute("INSERT INTO profiles (user_id) VALUES (?)", (user_id,))
        conn.commit()
        return {"id": user_id, "email": email.lower().strip()}
    except sqlite3.IntegrityError:
        raise ValueError("Email already registered")
    finally:
        conn.close()


def authenticate_user(email: str, password: str) -> dict:
    """Verify credentials. Returns {"id", "email", "token"} or raises ValueError."""
    conn = get_db()
    row = conn.execute(
        "SELECT id, email, password FROM users WHERE email = ?",
        (email.lower().strip(),),
    ).fetchone()
    conn.close()
    if not row or not check_password(password, row["password"]):
        raise ValueError("Invalid email or password")
    token = create_session_token(row["id"])
    return {"id": row["id"], "email": row["email"], "token": token}


# ─── Profile CRUD ───

def get_profile(user_id: int) -> dict:
    """Get student profile. Returns dict of profile fields."""
    conn = get_db()
    row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    if not row:
        return {}
    return {
        "full_name": row["full_name"] or "",
        "phone": row["phone"] or "",
        "marks_10th": row["marks_10th"] or 0,
        "marks_12th": row["marks_12th"] or 0,
        "favorite_subject": row["favorite_subject"] or "",
        "interests": row["interests"] or "",
        "skills": row["skills"] or "",
        "achievements": row["achievements"] or "",
        "career_goal": row["career_goal"] or "",
        "last_career": row["last_career"] or "",
    }


def update_profile(user_id: int, data: dict) -> dict:
    """Update student profile. Only updates provided fields."""
    allowed = {
        "full_name", "phone", "marks_10th", "marks_12th",
        "favorite_subject", "interests", "skills", "achievements",
        "career_goal", "last_career",
    }
    fields = {k: v for k, v in data.items() if k in allowed}
    if not fields:
        return get_profile(user_id)

    # Validate numeric mark fields
    for field in ("marks_10th", "marks_12th"):
        if field in fields:
            raw_val = fields[field]
            if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
                fields[field] = None
                continue
            try:
                v = float(raw_val)
            except (TypeError, ValueError):
                raise ValueError(f"{field} must be a number between 0 and 100")
            if not (0.0 <= v <= 100.0):
                raise ValueError(f"{field} must be between 0 and 100")
            fields[field] = v

    # Sanitize string fields: strip HTML tags to prevent XSS when values
    # are later rendered inside HTML pages.
    import re as _re
    _HTML_TAG = _re.compile(r"<[^>]+>")
    _STRING_FIELDS = {"full_name", "phone", "favorite_subject", "interests",
                      "skills", "achievements", "career_goal", "last_career"}
    for field in _STRING_FIELDS:
        if field in fields and isinstance(fields[field], str):
            fields[field] = _HTML_TAG.sub("", fields[field]).strip()

    set_clause = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [user_id]

    conn = get_db()
    conn.execute(
        f"UPDATE profiles SET {set_clause}, updated_at = datetime('now') WHERE user_id = ?",
        values,
    )
    conn.commit()
    conn.close()
    return get_profile(user_id)


# ─── Migrate existing users from users.txt ───

def migrate_from_text_file():
    """One-time migration: import old users into SQLite with a temporary password."""
    txt_path = Path(__file__).resolve().parent / "users.txt"
    if not txt_path.exists():
        return
    conn = get_db()
    migrated = 0
    with open(txt_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(",", 1)
            if len(parts) != 2:
                continue
            email = parts[0].lower().strip()
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                continue
            # Old SHA256 hashes can't be reversed — set temp bcrypt password
            temp_pw = hash_password("changeme123")
            cur = conn.execute("INSERT INTO users (email, password) VALUES (?, ?)", (email, temp_pw))
            conn.execute("INSERT INTO profiles (user_id) VALUES (?)", (cur.lastrowid,))
            migrated += 1
    conn.commit()
    conn.close()
    if migrated:
        _logger.info("[DB] Migrated %d user(s) from users.txt. Temp password set — users must reset.", migrated)


# Initialize on import
init_db()
migrate_from_text_file()


# ─── Counselor conversation history ───

HISTORY_KEEP = 20  # max messages per user stored in DB

def get_conversation_history(user_id: int) -> list:
    """Return the last HISTORY_KEEP messages for a user as [{"role":…,"content":…}, …]."""
    conn = get_db()
    rows = conn.execute(
        "SELECT role, content FROM counselor_history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, HISTORY_KEEP),
    ).fetchall()
    conn.close()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def append_conversation_message(user_id: int, role: str, content: str) -> None:
    """Append a message to the user's counselor history, pruning old entries."""
    conn = get_db()
    conn.execute(
        "INSERT INTO counselor_history (user_id, role, content) VALUES (?, ?, ?)",
        (user_id, role, content),
    )
    # Keep only the latest HISTORY_KEEP * 2 rows per user
    conn.execute(
        """DELETE FROM counselor_history WHERE user_id = ? AND id NOT IN (
               SELECT id FROM counselor_history WHERE user_id = ? ORDER BY id DESC LIMIT ?
           )""",
        (user_id, user_id, HISTORY_KEEP * 2),
    )
    conn.commit()
    conn.close()


def clear_conversation_history(user_id: int) -> None:
    """Wipe all counselor history for a user (e.g. 'New Chat')."""
    conn = get_db()
    conn.execute("DELETE FROM counselor_history WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()


# ─── Recommendation feedback ───

def save_recommendation_feedback(user_id: int | None, category: str, career: str, rating: int, feature_snapshot: str | None = None) -> None:
    """Store a thumbs-up (+1) or thumbs-down (-1) for a recommended career with optional feature snapshot."""
    conn = get_db()
    conn.execute(
        "INSERT INTO recommendation_feedback (user_id, category, career, rating, feature_snapshot) VALUES (?, ?, ?, ?, ?)",
        (user_id, category, career, rating, feature_snapshot),
    )
    conn.commit()
    conn.close()


def get_feedback_summary() -> list:
    """Return aggregated feedback counts per career (for admin analytics)."""
    conn = get_db()
    rows = conn.execute(
        """SELECT career, category,
                  SUM(CASE WHEN rating=1 THEN 1 ELSE 0 END) AS thumbs_up,
                  SUM(CASE WHEN rating=-1 THEN 1 ELSE 0 END) AS thumbs_down,
                  COUNT(*) AS total
           FROM recommendation_feedback
           GROUP BY career, category
           ORDER BY total DESC""",
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_guardrail_event(user_id: int | None, category: str, raw_pred: str, overridden_pred: str, reason: str) -> None:
    """Log a guardrail trigger event when ML prediction is overridden by category whitelist rules."""
    try:
        with db_connection() as conn:
            conn.execute(
                """INSERT INTO guardrail_events (user_id, category, raw_prediction, overridden_prediction, reason)
                   VALUES (?, ?, ?, ?, ?)""",
                (user_id, category, raw_pred, overridden_pred, reason),
            )
            conn.commit()
    except Exception as e:
        _logger.error("[Guardrail DB] Failed to log guardrail event: %s", e)


def save_dashboard_snapshot(key: str, data: dict) -> None:
    """Save or update pre-aggregated dashboard JSON snapshot in database."""
    try:
        with db_connection() as conn:
            snapshot_json = json.dumps(data)
            conn.execute(
                """INSERT INTO dashboard_snapshots (snapshot_key, snapshot_json, created_at)
                   VALUES (?, ?, datetime('now'))
                   ON CONFLICT(snapshot_key) DO UPDATE SET
                       snapshot_json=excluded.snapshot_json,
                       created_at=datetime('now')""",
                (key, snapshot_json),
            )
            conn.commit()
    except Exception as e:
        _logger.error("[Dashboard DB] Failed to save snapshot for %s: %s", key, e)


def get_latest_dashboard_snapshot(key: str) -> dict | None:
    """Fetch pre-aggregated dashboard snapshot dict from database if present."""
    try:
        with db_connection() as conn:
            row = conn.execute(
                "SELECT snapshot_json FROM dashboard_snapshots WHERE snapshot_key = ?",
                (key,),
            ).fetchone()
            if row and row["snapshot_json"]:
                return json.loads(row["snapshot_json"])
    except Exception as e:
        _logger.error("[Dashboard DB] Failed to fetch snapshot for %s: %s", key, e)
    return None


def run_db_integrity_check() -> dict:
    """Execute SQLite integrity_check and foreign_key_check pragmas."""
    with db_connection() as conn:
        integrity_rows = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
        fk_rows = [dict(r) for r in conn.execute("PRAGMA foreign_key_check").fetchall()]
        return {
            "integrity_ok": integrity_rows == ["ok"],
            "integrity_messages": integrity_rows,
            "foreign_key_violations": fk_rows,
        }


def cleanup_expired_records() -> dict[str, int]:
    """Safely delete expired/revoked sessions, expired/consumed reset tokens, and expired OTPs."""
    with db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        cur_sess = conn.execute(
            "DELETE FROM user_sessions WHERE revoked_at IS NOT NULL OR expires_at <= datetime('now')"
        )
        cur_prt = conn.execute(
            """
            DELETE FROM password_reset_tokens
            WHERE expires_at <= datetime('now')
               OR consumed_at IS NOT NULL
               OR invalidated_at IS NOT NULL
            """
        )
        cur_otp = conn.execute(
            "DELETE FROM otp_codes WHERE expires_at <= datetime('now')"
        )
        conn.commit()
        return {
            "deleted_sessions": cur_sess.rowcount,
            "deleted_reset_tokens": cur_prt.rowcount,
            "deleted_otp_codes": cur_otp.rowcount,
        }

