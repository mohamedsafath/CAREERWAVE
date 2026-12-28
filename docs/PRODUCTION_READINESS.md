# CareerWave — completion plan and release gates

Baseline: upstream main fc4a85f148a284122a958b35e9f059dfe9f6b612.
Audit scope: tracked Flask app, routers, data access, model registry, AI adapter,
frontend entrypoints, deployment, CI and representative offline tests.

## Phase 1 — reproducible start and offline gates (implemented in this change)
- Correct root deployment path, dependencies, CI discovery and test execution.
- Use Python 3.12 and explicitly declare tested runtime dependency versions.
- Read repository-root configuration before service imports; use configurable
  isolated SQLite paths in CI.
- Use one Gunicorn worker, report liveness and ML-data availability.
- Prevent client-side rate-limit overrides; enforce bcrypt password byte limit
  and HTTPS cookie configuration. Temporarily disable password recovery until
  verified delivery and reset protections are in place.
- Add negative-path regression tests; repair stale tests to exercise actual
  provider interfaces and database exception contracts.

## Phase 2 — restore reproducible ML and analytics (partially restored locally)
See [MODEL_RECOVERY.md](MODEL_RECOVERY.md) for verified artifacts, inference tests and outstanding dataset/evaluation blockers.
- Inventory original, authorized training datasets, model artifacts, encoders,
  feature schemas and provenance. The public Git tree excludes CSV/XLSX and
  serialized models. The registry references files not present in a fresh clone.
- Restore a licensed, de-identified dataset or produce clearly labeled synthetic
  demo data. Do not invent historical accuracy values or label demo results as
  validated real-world outcomes.
- Build a deterministic training command, record model/data hashes and
  dependency versions, test training/loading and model registry activation.
- Validate career classifier, CWI prediction, career-data and dashboards;
  distinguish rule fallback from learned prediction and missing data from actual
  analytics. Re-run metrics on held-out data before claiming accuracy.
- Acceptance: documented fresh-clone startup with assets, valid predictions,
  dashboards using known data, reproducible evaluation report.

## Phase 3 — privacy, identity, and AI safety (production blocker)
- Implement verified email recovery: code never returned to requesting client,
  expiry, one-time use, rate limits per account and network, delivery failure
  handling, generic responses, and session revocation. Test only with mocks.
- Review session token exposure, CSRF, authorization on student-specific
  records, input validation, account enumeration, abuse prevention and
  authentication tests. Review legacy tracked user data for removal only with
  owner's approval; never commit secrets or personally identifying training data.
- Authenticate and limit provider-backed endpoints, cap usage and enforce
  timeouts; make fallback/degraded mode explicit. Test provider errors with mocks
  and validate the provider separately with an authorized key.
- Bound task queue/cache sizes, expire results, ensure access is scoped.
- Acceptance: security regression suite, verified recovery, no private data
  leaks, no unbounded anonymous paid-provider usage.

## Phase 4 — persistence and reliability
- Version database migrations, use durable storage for a real deployment.
- Validate existing PostgreSQL migration utility and implement/test runtime
  adapter if migrating; do not assume the utility alone enables PostgreSQL.
- Externalize rate limits/task status for multi-worker operation; add
  concurrency, restart/recovery and backup/restore tests.
- Add structured logs without personal data and separate readiness checks from
  process liveness.
- Acceptance: restart preserves test accounts, backups restore, no lost or
  cross-user task results.

## Phase 5 — product verification and public demo
- Trace frontend/API contracts and test every main user journey: registration,
  profile, survey, career recommendations, counselor, Scout, resume helper,
  fit score, mindmaps, PDF and dashboards.
- Add browser tests, accessibility/mobile review, privacy notices and clear
  unavailable-feature states. Keep historical reports distinct from new tests.
- Deploy to a staging service, verify health, test demo accounts and real AI
  provider (with consent), confirm spending and data-retention limits.
- Only then promote a public demo; update portfolio and LinkedIn after success.

## Validation scope
Phase 1 is an offline foundation, not a claim that the absent ML assets or
cloud deployment have been restored. CI must be run remotely on the reviewed
branch and the entire release checklist completed before merging/deploying.
