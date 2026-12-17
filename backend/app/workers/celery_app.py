from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "databridge",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    task_time_limit=settings.default_migration_timeout_seconds + 120,
    task_soft_time_limit=settings.default_migration_timeout_seconds,
    task_routes={
        "app.workers.tasks.run_migration_task": {"queue": "migrations"},
        "app.workers.tasks.cleanup_expired_exports_task": {"queue": "maintenance"},
    },
    beat_schedule={
        "cleanup-expired-exports-hourly": {
            "task": "app.workers.tasks.cleanup_expired_exports_task",
            "schedule": crontab(minute=0),
        }
    },
)
