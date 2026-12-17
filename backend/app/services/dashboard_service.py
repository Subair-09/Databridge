from __future__ import annotations

import shutil
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.redis_client import progress_broker
from app.models.admin_user import AdminUser, AppSetting
from app.models.audit_log import AuditLog
from app.models.export_package import ExportPackage
from app.models.migration import Migration
from app.schemas.dashboard import (
    ActivityPoint,
    DashboardActivityResponse,
    DashboardOverviewResponse,
    SettingsResponse,
    SettingsUpdateRequest,
)
from app.services.audit_service import record_audit_log


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_system_health(db: Session | None = None) -> dict[str, Any]:
    settings = get_settings()
    db_health = check_database_health()
    redis_health = progress_broker.check_health()

    storage_dir = settings.export_dir_path
    storage_ok = storage_dir.exists() and storage_dir.is_dir()
    disk = shutil.disk_usage(storage_dir)
    free_gb = round(disk.free / (1024 ** 3), 2)
    total_gb = round(disk.total / (1024 ** 3), 2)
    used_percent = round(((disk.total - disk.free) / max(1, disk.total)) * 100, 1)

    active_migrations = 0
    failed_migrations = 0
    if db is not None and db_health["status"] == "healthy":
        try:
            active_migrations = int(
                db.execute(
                    select(func.count(Migration.id)).where(
                        Migration.status.in_(["connecting", "running", "validating"])
                    )
                ).scalar_one()
            )
            failed_migrations = int(
                db.execute(
                    select(func.count(Migration.id)).where(Migration.status == "failed")
                ).scalar_one()
            )
        except Exception:
            pass

    if settings.use_local_background_runner:
        worker_status = "healthy"
        redis_required_ok = True
    else:
        redis_required_ok = redis_health["status"] == "healthy"
        worker_status = "healthy" if redis_required_ok else "unhealthy"

    storage_critical = (not storage_ok) or (free_gb < 0.25)
    storage_warning = (not storage_critical) and (used_percent >= 90 or free_gb < 2.0)

    all_required_healthy = (
        db_health["status"] == "healthy"
        and (not storage_critical)
        and redis_required_ok
    )
    overall = "online" if all_required_healthy else "degraded"

    return {
        "overall": overall,
        "api": {"status": "healthy"},
        "version": settings.app_version,
        "environment": settings.app_env,
        "database": db_health,
        "redis": redis_health,
        "worker": {
            "status": worker_status,
            "mode": "local_thread_runner" if settings.use_local_background_runner else "celery",
        },
        "storage": {
            "status": "unhealthy" if storage_critical else ("warning" if storage_warning else "healthy"),
            "free_gb": free_gb,
            "total_gb": total_gb,
            "used_percent": used_percent,
        },
        "jobs": {
            "active_migrations": active_migrations,
            "failed_migrations": failed_migrations,
        },
    }


def get_dashboard_overview(db: Session, *, user: AdminUser) -> DashboardOverviewResponse:
    base = select(Migration)
    if user.role != "admin":
        base = base.where(Migration.owner_id == user.id)

    all_migs = list(
        db.execute(
            base.options(
                selectinload(Migration.collections),
                selectinload(Migration.export_package),
            ).order_by(desc(Migration.created_at))
        ).scalars().all()
    )

    total = len(all_migs)
    successful = sum(1 for m in all_migs if m.status == "completed")
    with_errors = sum(1 for m in all_migs if m.status == "completed_with_errors")
    failed = sum(1 for m in all_migs if m.status == "failed")
    active = sum(1 for m in all_migs if m.status in ("pending", "connecting", "running", "validating"))
    total_bytes = sum(int(m.package_size or 0) for m in all_migs)
    total_records = sum(int(m.exported_documents or 0) for m in all_migs)
    finished = successful + with_errors + failed
    success_rate = round((successful / finished) * 100, 1) if finished > 0 else 0.0

    latest_export = None
    for m in all_migs:
        pkg = m.export_package
        if pkg and pkg.status == "available" and m.status in ("completed", "completed_with_errors"):
            latest_export = {
                "export_id": pkg.id,
                "migration_id": m.migration_id,
                "source_name": m.source_name,
                "filename": pkg.filename,
                "file_size": pkg.file_size,
                "created_at": pkg.created_at.isoformat(),
                "expires_at": pkg.expires_at.isoformat(),
            }
            break

    recent_migrations = [
        {
            "id": m.id,
            "migration_id": m.migration_id,
            "source_name": m.source_name,
            "collections_count": len(m.collections),
            "total_documents": m.total_documents,
            "exported_documents": m.exported_documents,
            "failed_documents": m.failed_documents,
            "status": m.status,
            "package_size": m.package_size,
            "created_at": m.created_at.isoformat(),
            "completed_at": m.completed_at.isoformat() if m.completed_at else None,
            "export_id": m.export_package.id if (m.export_package and m.export_package.status == "available") else None,
        }
        for m in all_migs[:6]
    ]

    audit_stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(8)
    if user.role != "admin":
        audit_stmt = audit_stmt.where(AuditLog.user_id == user.id)
    audits = list(db.execute(audit_stmt).scalars().all())
    recent_activity = [
        {
            "id": a.id,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "metadata": a.metadata_json,
            "created_at": a.created_at.isoformat(),
        }
        for a in audits
    ]

    return DashboardOverviewResponse(
        total_migrations=total,
        successful_migrations=successful,
        completed_with_errors_migrations=with_errors,
        failed_migrations=failed,
        active_migrations=active,
        total_data_exported_bytes=total_bytes,
        total_records_exported=total_records,
        success_rate_percent=success_rate,
        latest_export=latest_export,
        recent_migrations=recent_migrations,
        recent_activity=recent_activity,
        system_health=get_system_health(db),
    )


def get_dashboard_activity(db: Session, *, user: AdminUser, days: int = 30) -> DashboardActivityResponse:
    days = max(7, min(days, 90))
    now = _utcnow()
    start_date = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)

    stmt = select(Migration).where(Migration.created_at >= start_date)
    if user.role != "admin":
        stmt = stmt.where(Migration.owner_id == user.id)
    migs = list(db.execute(stmt).scalars().all())

    buckets: dict[str, dict[str, int]] = {}
    for i in range(days):
        day_str = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")
        buckets[day_str] = {"total": 0, "successful": 0, "failed": 0, "records": 0}

    for m in migs:
        day_str = m.created_at.strftime("%Y-%m-%d")
        if day_str in buckets:
            buckets[day_str]["total"] += 1
            if m.status == "completed":
                buckets[day_str]["successful"] += 1
            elif m.status in ("failed", "completed_with_errors"):
                buckets[day_str]["failed"] += 1
            buckets[day_str]["records"] += int(m.exported_documents or 0)

    points = [
        ActivityPoint(
            date=d,
            total=vals["total"],
            successful=vals["successful"],
            failed=vals["failed"],
            records=vals["records"],
        )
        for d, vals in buckets.items()
    ]
    return DashboardActivityResponse(days=days, points=points)


def _read_setting(db: Session, key: str, default: Any) -> Any:
    row = db.execute(select(AppSetting).where(AppSetting.key == key)).scalar_one_or_none()
    if row and isinstance(row.value_json, dict) and "value" in row.value_json:
        return row.value_json["value"]
    return default


def _write_setting(db: Session, key: str, value: Any, user_id: str) -> None:
    row = db.execute(select(AppSetting).where(AppSetting.key == key)).scalar_one_or_none()
    if row:
        row.value_json = {"value": value}
        row.updated_by = user_id
    else:
        db.add(AppSetting(key=key, value_json={"value": value}, updated_by=user_id))


def get_settings_payload(db: Session, *, user: AdminUser) -> SettingsResponse:
    settings = get_settings()
    audits = list(
        db.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(25)).scalars().all()
    )
    return SettingsResponse(
        account={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        },
        security={
            "session_timeout_minutes": _read_setting(db, "session_timeout_minutes", settings.access_token_expire_minutes),
            "login_max_attempts": _read_setting(db, "login_max_attempts", settings.login_rate_limit_max_attempts),
            "export_retention_days": _read_setting(db, "export_retention_days", settings.default_export_retention_days),
            "credential_handling": "Ephemeral Fernet-encrypted in-flight transit; raw MongoDB URIs are never persisted in PostgreSQL or logged.",
        },
        migration={
            "default_batch_size": _read_setting(db, "default_batch_size", settings.default_batch_size),
            "sql_chunk_size_mb": _read_setting(db, "sql_chunk_size_mb", settings.default_sql_chunk_mb),
            "default_mapping_strategy": _read_setting(db, "default_mapping_strategy", "relational"),
            "default_export_format": _read_setting(db, "default_export_format", "mysql_zip"),
            "migration_timeout_seconds": _read_setting(
                db, "migration_timeout_seconds", settings.default_migration_timeout_seconds
            ),
            "include_original_json_default": _read_setting(db, "include_original_json_default", True),
        },
        system=get_system_health(db),
        recent_audit_logs=[
            {
                "id": a.id,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "ip_address": a.ip_address,
                "metadata": a.metadata_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    )


def update_settings(
    db: Session,
    *,
    user: AdminUser,
    payload: SettingsUpdateRequest,
    ip_address: Optional[str] = None,
) -> SettingsResponse:
    changes = payload.model_dump(exclude_none=True)
    for key, val in changes.items():
        _write_setting(db, key, val, user.id)
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="settings.updated",
        resource_type="app_settings",
        ip_address=ip_address,
        metadata={"updated_keys": sorted(changes.keys())},
    )
    return get_settings_payload(db, user=user)
