from __future__ import annotations

import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.redis_client import progress_broker
from app.core.security import encrypt_ephemeral_uri
from app.models.admin_user import AdminUser
from app.models.migration import Migration, MigrationCollection, MigrationConfiguration
from app.mongodb.uri_validator import MongoUriValidationError, validate_mongo_uri
from app.repositories.migration_repo import count_active_migrations, get_migration_by_code_or_id
from app.schemas.migration import CreateMigrationRequest, MigrationProgressResponse
from app.services.audit_service import record_audit_log
from app.transformation.schema_mapper import sanitize_mysql_identifier
from app.workers.runner import execute_migration_pipeline


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _generate_migration_code(db: Session) -> str:
    today = _utcnow().strftime("%Y%m%d")
    prefix = f"MB-{today}-"
    existing = int(
        db.execute(
            select(func.count(Migration.id)).where(Migration.migration_id.like(f"{prefix}%"))
        ).scalar_one()
    )
    for offset in range(1, 50):
        candidate = f"{prefix}{existing + offset:03d}"
        exists = db.execute(select(Migration.id).where(Migration.migration_id == candidate)).scalar_one_or_none()
        if not exists:
            return candidate
    return f"{prefix}{secrets.token_hex(3).upper()}"


def _check_access(migration: Migration, user: AdminUser) -> None:
    if user.role != "admin" and migration.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this migration.")


def create_migration(
    db: Session,
    *,
    user: AdminUser,
    payload: CreateMigrationRequest,
    ip_address: Optional[str] = None,
) -> Migration:
    try:
        parsed_uri = validate_mongo_uri(payload.uri)
    except MongoUriValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    distinct_dbs = sorted({c.database_name for c in payload.collections})
    source_name = (
        payload.source_name.strip()
        if payload.source_name and payload.source_name.strip()
        else (distinct_dbs[0] if len(distinct_dbs) == 1 else f"{distinct_dbs[0]} (+{len(distinct_dbs) - 1} dbs)")
    )

    mig_code = _generate_migration_code(db)
    migration = Migration(
        migration_id=mig_code,
        owner_id=user.id,
        source_name=source_name,
        masked_source_host=parsed_uri.masked_host,
        status="pending",
        current_stage="Pending",
        progress_percent=0.0,
    )
    db.add(migration)
    db.flush()

    used_tables: set[str] = set()
    multi_db = len(distinct_dbs) > 1
    for item in payload.collections:
        raw_tbl = f"{item.database_name}_{item.collection_name}" if multi_db else item.collection_name
        tbl_name = sanitize_mysql_identifier(raw_tbl, used_tables, prefix_if_digit="tbl_")
        db.add(
            MigrationCollection(
                migration_id=migration.id,
                database_name=item.database_name,
                collection_name=item.collection_name,
                target_table_name=tbl_name,
                status="pending",
            )
        )

    cfg = payload.configuration
    schema_mapping_dict = None
    if cfg.tables is not None:
        schema_mapping_dict = {
            "tables": [t.model_dump() for t in cfg.tables],
            "relationships": [r.model_dump() for r in (cfg.relationships or [])],
        }

    db.add(
        MigrationConfiguration(
            migration_id=migration.id,
            batch_size=cfg.batch_size,
            mapping_strategy=cfg.mapping_strategy,
            preserve_object_ids=cfg.preserve_object_ids,
            convert_nested_documents=cfg.convert_nested_documents,
            handle_arrays=cfg.handle_arrays,
            create_primary_keys=cfg.create_primary_keys,
            create_relationships=cfg.create_relationships,
            null_handling=cfg.null_handling,
            date_conversion=cfg.date_conversion,
            sql_chunk_size_mb=cfg.sql_chunk_size_mb,
            sql_chunk_rows=cfg.sql_chunk_rows,
            compress_sql_files=cfg.compress_sql_files,
            include_original_json=cfg.include_original_json,
            include_checksums=cfg.include_checksums,
            schema_mapping_json=schema_mapping_dict,
        )
    )
    db.commit()

    # Store encrypted URI ONLY ephemerally (never written to PostgreSQL)
    progress_broker.store_ephemeral_secret(mig_code, encrypt_ephemeral_uri(payload.uri))

    record_audit_log(
        db,
        user_id=user.id,
        action="migration.created",
        resource_type="migration",
        resource_id=mig_code,
        ip_address=ip_address,
        metadata={
            "source_name": source_name,
            "collections_count": len(payload.collections),
            "mapping_strategy": cfg.mapping_strategy,
        },
    )

    if payload.start_immediately:
        start_migration(db, migration_identifier=mig_code, user=user, ip_address=ip_address)

    loaded = get_migration_by_code_or_id(db, mig_code)
    assert loaded is not None
    return loaded


def _dispatch_worker(
    db: Session,
    migration: Migration,
    *,
    resume_from_checkpoint: bool = False,
    session_factory=None,
) -> None:
    settings = get_settings()
    resolved_factory = session_factory or SessionLocal
    if settings.use_local_background_runner:
        t = threading.Thread(
            target=execute_migration_pipeline,
            args=(migration.id,),
            kwargs={
                "resume_from_checkpoint": resume_from_checkpoint,
                "db_session_factory": resolved_factory,
            },
            daemon=True,
            name=f"databridge-mig-{migration.migration_id}",
        )
        t.start()
        return

    # Production path: Celery + Redis
    try:
        from app.workers.tasks import run_migration_task

        async_res = run_migration_task.delay(migration.id, resume_from_checkpoint=resume_from_checkpoint)
        migration.celery_task_id = str(async_res.id)
        db.commit()
    except Exception:
        # Safe fallback ONLY if Redis broker is unreachable in local dev
        if settings.app_env != "production":
            t = threading.Thread(
                target=execute_migration_pipeline,
                args=(migration.id,),
                kwargs={
                    "resume_from_checkpoint": resume_from_checkpoint,
                    "db_session_factory": resolved_factory,
                },
                daemon=True,
            )
            t.start()
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Background job queue (Redis/Celery) is currently unavailable.",
            )


def start_migration(
    db: Session,
    *,
    migration_identifier: str,
    user: AdminUser,
    uri_override: Optional[str] = None,
    ip_address: Optional[str] = None,
    session_factory=None,
) -> Migration:
    settings = get_settings()
    migration = get_migration_by_code_or_id(db, migration_identifier)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    _check_access(migration, user)

    if migration.status in ("connecting", "running", "validating"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Migration is already running.",
        )

    if count_active_migrations(db) >= settings.max_concurrent_migrations:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Maximum concurrent migrations ({settings.max_concurrent_migrations}) reached. Wait for an active job to complete.",
        )

    if uri_override:
        try:
            validate_mongo_uri(uri_override)
        except MongoUriValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        progress_broker.store_ephemeral_secret(migration.migration_id, encrypt_ephemeral_uri(uri_override))

    if not progress_broker.get_ephemeral_secret(migration.migration_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MongoDB connection URI is required to start this migration (credentials are not stored permanently).",
        )

    migration.status = "connecting"
    migration.current_stage = "Queued for extraction"
    migration.error_summary = None
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="migration.started",
        resource_type="migration",
        resource_id=migration.migration_id,
        ip_address=ip_address,
    )

    _dispatch_worker(db, migration, resume_from_checkpoint=False, session_factory=session_factory)
    return migration


def retry_migration(
    db: Session,
    *,
    migration_identifier: str,
    user: AdminUser,
    uri: str,
    resume_from_checkpoint: bool = True,
    ip_address: Optional[str] = None,
    session_factory=None,
) -> Migration:
    migration = get_migration_by_code_or_id(db, migration_identifier)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    _check_access(migration, user)

    if migration.status not in ("failed", "cancelled", "completed_with_errors", "completed"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot retry migration in '{migration.status}' state.",
        )

    try:
        validate_mongo_uri(uri)
    except MongoUriValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    progress_broker.store_ephemeral_secret(migration.migration_id, encrypt_ephemeral_uri(uri))

    # Only resume from checkpoint if previous status was failed/cancelled and checkpoint exists
    can_resume = resume_from_checkpoint and migration.status in ("failed", "cancelled") and any(
        c.last_processed_id is not None for c in migration.collections
    )

    migration.status = "connecting"
    migration.current_stage = "Resuming from checkpoint" if can_resume else "Retrying migration"
    migration.error_summary = None
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="migration.retried",
        resource_type="migration",
        resource_id=migration.migration_id,
        ip_address=ip_address,
        metadata={"resume_from_checkpoint": can_resume},
    )

    _dispatch_worker(db, migration, resume_from_checkpoint=can_resume, session_factory=session_factory)
    return migration


def cancel_migration(
    db: Session,
    *,
    migration_identifier: str,
    user: AdminUser,
    ip_address: Optional[str] = None,
) -> Migration:
    migration = get_migration_by_code_or_id(db, migration_identifier)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    _check_access(migration, user)

    if migration.status in ("completed", "completed_with_errors", "failed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Migration is already in terminal state '{migration.status}'.",
        )

    progress_broker.set_cancel_flag(migration.migration_id)
    if migration.status == "pending":
        migration.status = "cancelled"
        migration.current_stage = "Migration cancelled"
        migration.completed_at = _utcnow()
        progress_broker.clear_ephemeral_secret(migration.migration_id)
        db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="migration.cancel_requested",
        resource_type="migration",
        resource_id=migration.migration_id,
        ip_address=ip_address,
    )
    return migration


def delete_migration(
    db: Session,
    *,
    migration_identifier: str,
    user: AdminUser,
    ip_address: Optional[str] = None,
) -> dict:
    migration = get_migration_by_code_or_id(db, migration_identifier)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    _check_access(migration, user)

    if migration.status in ("connecting", "running", "validating"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an active migration. Cancel it first.",
        )

    mig_code = migration.migration_id
    source_name = migration.source_name
    file_removed = False
    if migration.export_package and migration.export_package.storage_path:
        zip_path = Path(migration.export_package.storage_path)
        if zip_path.exists() and zip_path.is_file():
            zip_path.unlink(missing_ok=True)
            file_removed = True

    progress_broker.clear_ephemeral_secret(mig_code)
    progress_broker.clear_cancel_flag(mig_code)

    db.delete(migration)
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="migration.deleted",
        resource_type="migration",
        resource_id=mig_code,
        ip_address=ip_address,
        metadata={"source_name": source_name, "export_file_removed": file_removed},
    )
    return {"message": f"Migration {mig_code} deleted successfully.", "migration_id": mig_code}


def get_migration_progress(db: Session, *, migration_identifier: str, user: AdminUser) -> MigrationProgressResponse:
    migration = get_migration_by_code_or_id(db, migration_identifier)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    _check_access(migration, user)

    cached = progress_broker.get_latest_progress(migration.migration_id)
    if cached and cached.get("status") == migration.status:
        return MigrationProgressResponse(**cached)

    elapsed = 0.0
    if migration.started_at:
        start = migration.started_at
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        end = migration.completed_at or _utcnow()
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        elapsed = round(max(0.0, (end - start).total_seconds()), 2)

    return MigrationProgressResponse(
        migration_id=migration.migration_id,
        source_name=migration.source_name,
        status=migration.status,
        current_stage=migration.current_stage,
        current_collection=migration.current_collection,
        documents_processed=migration.extracted_documents,
        total_estimated_documents=migration.total_documents,
        successful_records=migration.exported_documents,
        failed_records=migration.failed_documents,
        skipped_records=migration.skipped_documents,
        progress_percent=migration.progress_percent,
        current_batch=migration.current_batch,
        elapsed_seconds=elapsed,
        estimated_remaining_seconds=None,
        error_summary=migration.error_summary,
        export_id=migration.export_package.id if migration.export_package else None,
        updated_at=migration.updated_at,
    )
