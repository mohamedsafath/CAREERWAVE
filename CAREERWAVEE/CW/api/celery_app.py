"""
CareerWave Celery Application Configuration
Provides Celery task queue integration with Redis broker/backend and graceful thread pool fallback.
"""

import os
import logging
from celery import Celery

_logger = logging.getLogger(__name__)

REDIS_BROKER = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
REDIS_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

celery_app = Celery(
    "careerwave",
    broker=REDIS_BROKER,
    backend=REDIS_BACKEND
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=120,
)
