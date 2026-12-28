"""
Structured JSON Logger for CareerWave
Formats Python logging records into structured JSON lines.
Logs security events (auth fail/lockout), guardrail overrides, LLM fallbacks, and uncaught exceptions.
"""

import json
import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path


class JsonFormatter(logging.Formatter):
    """Custom Formatter that outputs log records as structured JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Include extra contextual fields if attached to log record
        if hasattr(record, "event_type"):
            log_obj["event_type"] = record.event_type
        if hasattr(record, "user_id"):
            log_obj["user_id"] = record.user_id
        if hasattr(record, "ip"):
            log_obj["ip"] = record.ip

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_obj)


def configure_structured_logging(log_file_path: Path | str | None = None) -> logging.Logger:
    """Configure and attach rotating JSON handler to root logger."""
    root_logger = logging.getLogger()
    
    # Avoid adding duplicate handlers if already configured
    if any(isinstance(h, RotatingFileHandler) for h in root_logger.handlers):
        return root_logger

    if log_file_path is None:
        log_file_path = os.getenv("CAREERWAVE_LOG_PATH") or Path(__file__).resolve().parent.parent / "careerwave.json.log"

    try:
        json_handler = RotatingFileHandler(str(log_file_path), maxBytes=5 * 1024 * 1024, backupCount=3)
    except OSError:
        json_handler = logging.StreamHandler()
    json_handler.setFormatter(JsonFormatter())
    json_handler.setLevel(logging.INFO)

    root_logger.addHandler(json_handler)
    return root_logger
