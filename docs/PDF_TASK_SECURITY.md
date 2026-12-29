# CareerWave PDF Task Security

## 1. Ownership & IDOR Prevention
- `services/task_manager.py` binds every async PDF task created via `POST /download/pdf` (`X-Async-Task: 1`) to `owner_id = user["id"]` from the authenticated session.
- `GET /download/pdf/status/<task_id>` and `GET /download/pdf/result/<task_id>` require `@require_auth` and pass `owner_id=user["id"]` (admins may inspect if `is_admin=True`). Cross-user requests return `{"forbidden": True}` -> HTTP `403`.

## 2. Memory Bounds, TTL & Account Deletion Cleanup
- `MAX_TASKS = 256` caps in-memory task retention, evicting the oldest completed/expired entries.
- `TASK_TTL_SECONDS = 900` (15 minutes) automatically expires stale task records via `_evict_expired_locked()`.
- `purge_owner_tasks(owner_id)` removes all tasks belonging to a user when `DELETE /api/auth/delete-account` is called.
