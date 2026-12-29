# Database Migration Guide (SQLite)

- `database.py:init_db()` is idempotent and non-destructive (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, and guarded `ALTER TABLE ... ADD COLUMN`).
- Existing `users`, `profiles`, `counselor_history`, `recommendation_feedback`, `otp_codes`, `failed_logins`, `guardrail_events`, and `dashboard_snapshots` data is preserved across upgrades.
- Multi-session revocation (`user_sessions`) and high-entropy reset tokens (`password_reset_tokens`) are added automatically with `ON DELETE CASCADE` foreign keys.
- Legacy `test_legacy_db_migration_preserves_users` and `run_db_integrity_check()` verify migration safety without altering existing accounts or password hashes.
