# Phase 5 Implementation Plan — Database, Infrastructure & Production Deployment Readiness

**Target Branch:** `careerwave/production-readiness`  
**Prerequisites:** Phase 1–4 complete locally and passing CI (`test` + `browser-e2e`).

## 1. Objectives

1. **Database Portability & Migrations (SQLite vs. PostgreSQL):**
   - Introduce clean database abstraction / migration versioning (e.g., Alembic or structured SQL migrations) supporting local SQLite and production PostgreSQL (`DATABASE_URL`).
   - Verify foreign keys, indexes, transactional integrity, and zero data-loss migration path.
2. **Background Tasks, Caching & Concurrency:**
   - Replace in-memory/thread-local PDF task tracking with durable storage or worker-safe queue semantics suitable for multi-worker Gunicorn deployments.
   - Ensure thread-safe/process-safe rate limiting and caching.
3. **Observability, Health Checks & Structured Logging:**
   - Harden `/health` / readiness probes (DB connectivity, disk/model artifact verification, non-secret status metadata).
   - Standardize JSON structured logging with `X-Request-ID` correlation across Gunicorn workers.
4. **Backup, Restore & Containerization:**
   - Provide `Dockerfile`, `docker-compose.yml` (app + PostgreSQL), and `.dockerignore`.
   - Document and script verified database backup/restore procedures.
5. **Production Security & Deployment Config:**
   - Validate Render / container deployment configuration, environment variable checklist (`SECRET_KEY`, `DATABASE_URL`, `SMTP_*`), and smoke-test checklist before any `main` merge.
