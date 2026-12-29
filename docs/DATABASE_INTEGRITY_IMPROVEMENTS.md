# Database Integrity & Indexing Improvements

## 1. Connection Lifecycle (`database.py`)
- `get_db()` configures `timeout=CAREERWAVE_DB_TIMEOUT_SECONDS` (default `15.0`s), `PRAGMA busy_timeout=15000`, `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, and `sqlite3.Row`.
- `db_connection()` context manager guarantees automatic rollback on unhandled exceptions and connection closure in `finally`.

## 2. Added Indexes
- `idx_counselor_history_user_id` on `counselor_history(user_id)`
- `idx_recommendation_feedback_user_id` on `recommendation_feedback(user_id)`
- `idx_otp_codes_email` on `otp_codes(email)`
- `idx_guardrail_events_created_at` on `guardrail_events(created_at)`
- `idx_user_sessions_active` on `user_sessions(user_id, revoked_at, expires_at)`

Verified via `EXPLAIN QUERY PLAN` in `tests/test_database_integrity.py`.

## 3. Integrity & Safe Cleanup
- `run_db_integrity_check()` runs `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
- `cleanup_expired_records()` runs inside `BEGIN IMMEDIATE` to delete expired/revoked `user_sessions`, expired/consumed/invalidated `password_reset_tokens`, and expired `otp_codes` while preserving active sessions and valid reset tokens.
