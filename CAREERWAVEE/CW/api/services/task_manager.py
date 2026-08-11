"""
CareerWave Background Task Manager
Handles async background execution, task status tracking, and temporary file/byte storage
for mindmap PNG rendering and PDF report generation.
"""

import uuid
import time
import threading
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Callable

_logger = logging.getLogger(__name__)

# In-memory task registry for status polling and asset retrieval
_tasks_lock = threading.Lock()
_task_store: Dict[str, Dict[str, Any]] = {}

# Thread pool for asynchronous background processing
_executor = ThreadPoolExecutor(max_workers=4)


def submit_background_task(task_fn: Callable, *args, **kwargs) -> str:
    """
    Enqueue a function to run asynchronously in the background.
    Returns a unique task_id.
    """
    task_id = str(uuid.uuid4())
    now = time.time()
    
    with _tasks_lock:
        _task_store[task_id] = {
            "task_id": task_id,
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
                    task["error"] = str(e)

    _executor.submit(_worker)
    return task_id


def get_task_status(task_id: str) -> Dict[str, Any] | None:
    """Return task status dict or None if task_id not found."""
    with _tasks_lock:
        task = _task_store.get(task_id)
        if not task:
            return None
        return {
            "task_id": task["task_id"],
            "status": task["status"],
            "created_at": task["created_at"],
            "error": task.get("error"),
            "summary": task.get("summary"),
            "has_result": task.get("result") is not None,
        }


def get_task_result(task_id: str) -> Dict[str, Any] | None:
    """Return full task output dictionary including result bytes/data if done."""
    with _tasks_lock:
        return _task_store.get(task_id)
