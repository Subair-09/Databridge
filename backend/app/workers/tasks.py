from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.export_package import ExportPackage
from app.workers.celery_app import celery_app
from app.workers.runner import execute_migration_pipeline

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.tasks.run_migration_task",
    bind=True,
    autoretry_for=(),
)
def run_migration_task(self, migration_pk: str, resume_from_checkpoint: bool = False) -> dict:
    logger.info("Starting Celery migration task %s for migration_pk=%s", self.request.id, migration_pk)
    return execute_migration_pipeline(
        migration_pk,
        resume_from_checkpoint=resume_from_checkpoint,
    )


@celery_app.task(name="app.workers.tasks.cleanup_expired_exports_task")
def cleanup_expired_exports_task() -> dict:
    """Mark expired export packages and securely remove expired ZIP files from disk."""
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    expired_count = 0
    removed_files = 0
    try:
        rows = db.execute(
            select(ExportPackage).where(
                ExportPackage.status == "available",
                ExportPackage.expires_at <= now,
            )
        ).scalars().all()
        for pkg in rows:
            pkg.status = "expired"
            expired_count += 1
            path = Path(pkg.storage_path)
            if path.exists():
                try:
                    path.unlink()
                    removed_files += 1
                except Exception as exc:
                    logger.warning("Failed to remove expired export file %s: %s", pkg.filename, exc)
        db.commit()
        return {"expired_packages": expired_count, "removed_files": removed_files}
    finally:
        db.close()
