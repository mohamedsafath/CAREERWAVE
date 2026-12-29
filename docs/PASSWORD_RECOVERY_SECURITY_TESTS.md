# Password Recovery Security Verification (`test_password_recovery.py`)

## Verified Test Coverage (9 Tests, Offline with `MockEmailProvider`)
1. `test_recovery_disabled_by_default_and_without_provider`: Confirms `503` when `CAREERWAVE_PASSWORD_RESET_ENABLED=false` or `CAREERWAVE_EMAIL_PROVIDER=disabled`.
2. `test_forgot_password_generic_responses_and_validation`: Confirms normalized email matching, identical `200` generic acknowledgment for existing and nonexistent accounts, and `400` on malformed/missing email.
3. `test_recovery_rate_limiting_and_delivery_failure`: Confirms 3-per-15-min per-account throttling (`429`), normal login remains unlocked, and delivery failure invalidates the pending token without leaking errors.
4. `test_token_digest_storage_expiry_and_multiple_requests`: Confirms SHA-256-only digest storage, prior-token invalidation on re-request, and rejection of expired tokens.
5. `test_concurrent_single_use_token_consumption`: Uses two synchronized threads (`threading.Barrier(2)`) to verify `BEGIN IMMEDIATE` allows exactly one thread (`ok`) and rejects the other (`rejected`).
6. `test_password_validation_does_not_consume_token`: Confirms weak passwords, confirmation mismatches, and `>72`-byte passwords fail `400` without consuming the valid token.
7. `test_recovery_browser_security_headers_csrf_and_logs`: Confirms `Referrer-Policy: no-referrer`, `Cache-Control: no-store, private`, CSRF enforcement, `CAREERWAVE_PUBLIC_BASE_URL` link construction (ignoring untrusted `Host` header), and zero raw tokens in logs.
8. `test_legacy_db_migration_preserves_users`: Confirms `init_db()` cleanly migrates a legacy SQLite database without losing existing users.
9. `test_end_to_end_14_step_password_recovery_workflow`: Exercises signup, two active sessions + one unrelated user session, reset request, mock email link extraction, DB digest check, password reset, token reuse rejection, old password rejection, new password login, revocation of both prior sessions across protected endpoints, and isolation of the unrelated user.

*Limitation: All email delivery tests use `MockEmailProvider`; real SMTP delivery remains unverified until a staging email provider is configured.*
