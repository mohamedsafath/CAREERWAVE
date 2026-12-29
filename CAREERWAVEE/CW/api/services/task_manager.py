"""
CareerWave Background Task Manager
Handles async background execution, bounded TTL task storage, and owner-scoped retrieval.
"""

import uuid
import time
import threading
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Callable, Optional

_logger = logging.getLogger(__name__)

MAX_TASKS = 256
TASK_TTL_SECONDS = 900

_tasks_lock = threading.Lock()
_task_store: Dict[str, Dict[str, Any]] = {}
_executor = ThreadPoolExecutor(max_workers=4)


def _evict_expired_locked(now: float) -> None:
    expired = [tid for tid, t in _task_store.items() if (now - t["created_at"]) > TASK_TTL_SECONDS]
    for tid in expired:
        _task_store.pop(tid, None)
    while len(_task_store) >= MAX_TASKS:
        oldest_tid = min(_task_store, key=lambda k: _task_store[k]["created_at"])
        _task_store.pop(oldest_tid, None)


def submit_background_task(task_fn: Callable, *args, owner_id: Optional[int] = None, **kwargs) -> str:
    """Enqueue a function to run asynchronously and bind it to owner_id."""
    task_id = str(uuid.uuid4())
    now = time.time()

    with _tasks_lock:
        _evict_expired_locked(now)
        _task_store[task_id] = {
            "task_id": task_id,
            "owner_id": owner_id,
            "status": "pending",
            "created_at": now,
            "result": None,
            "error": None,
            "summary": None,
            "content_type": None,
        }

    def _worker():
        try:
            res = task_fn(*args, **kwargs)
            with _tasks_lock:
                task = _task_store.get(task_id)
                if task:
                    task["status"] = "done"
                    if isinstance(res, dict):
                        task["result"] = res.get("data")
                        task["summary"] = res.get("summary")
                        task["content_type"] = res.get("content_type")
                    else:
                        task["result"] = res
        except Exception as e:
            _logger.exception("Background task %s failed", task_id)
            with _tasks_lock:
                task = _task_store.get(task_id)
                if task:
                    task["status"] = "failed"
                    task["error"] = "Task execution failed"

    _executor.submit(_worker)
    return task_id


def get_task_status(task_id: str, *, owner_id: Optional[int] = None) -> Dict[str, Any] | None:
    """Return task status dict if found and owned by owner_id, else None."""
    now = time.time()
    with _tasks_lock:
        _evict_expired_locked(now)
        task = _task_store.get(task_id)
        if not task:
            return None
        if task.get("owner_id") is not None and task.get("owner_id") != owner_id:
            return {"forbidden": True}
        return {
            "task_id": task["task_id"],
            "status": task["status"],
            "created_at": task["created_at"],
            "error": task.get("error"),
            "summary": task.get("summary"),
            "has_result": task.get("result") is not None,
        }


def get_task_result(task_id: str, *, owner_id: Optional[int] = None) -> Dict[str, Any] | None:
    """Return full task output dictionary if found and owned by owner_id."""
    now = time.time()
    with _tasks_lock:
        _evict_expired_locked(now)
        task = _task_store.get(task_id)
        if not task:
            return None
        if task.get("owner_id") is not None and task.get("owner_id") != owner_id:
            return {"forbidden": True}
        return task


def purge_owner_tasks(owner_id: int) -> int:
    """Remove all in-memory tasks owned by a deleted user."""
    with _tasks_lock:
        to_del = [tid for tid, t in _task_store.items() if t.get("owner_id") == owner_id]
        for tid in to_del:
            _task_store.pop(tid, None)
        return len(to_del)
