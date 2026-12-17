from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.models.admin_user import AdminUser
from app.models.export_package import ExportPackage
from app.models.migration import Migration
from app.schemas.export import ExportListResponse, ExportPackageResponse
from app.services.audit_service import record_audit_log


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _sync_expiry(db: Session, packages: list[ExportPackage]) -> None:
    now = _utcnow()
    dirty = False
    for pkg in packages:
        if pkg.status == "available" and _as_aware_utc(pkg.expires_at) <= now:
            pkg.status = "expired"
            dirty = True
    if dirty:
        db.commit()


def _to_export_response(pkg: ExportPackage) -> ExportPackageResponse:
    mig = pkg.migration
    file_path = Path(pkg.storage_path)
    file_exists = file_path.exists() and file_path.is_file()
    includes_json = bool(mig.configuration.include_original_json) if (mig and mig.configuration) else False
    return ExportPackageResponse(
        id=pkg.id,
        migration_id=pkg.migration_id,
        migration_code=mig.migration_id if mig else pkg.migration_id,
        source_name=mig.source_name if mig else "Unknown",
        filename=pkg.filename,
        file_size=pkg.file_size,
        checksum=pkg.checksum,
        status=pkg.status,
        download_count=pkg.download_count,
        last_downloaded_at=pkg.last_downloaded_at,
        expires_at=pkg.expires_at,
        deleted_at=pkg.deleted_at,
        created_at=pkg.created_at,
        file_exists=file_exists,
        includes_original_json=includes_json,
        migration_status=mig.status if mig else "completed",
    )


def list_exports(
    db: Session,
    *,
    user: AdminUser,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
) -> ExportListResponse:
    stmt = (
        select(ExportPackage)
        .join(Migration, ExportPackage.migration_id == Migration.id)
        .options(
            selectinload(ExportPackage.migration).selectinload(Migration.configuration)
        )
        .order_by(desc(ExportPackage.created_at))
    )
    if user.role != "admin":
        stmt = stmt.where(Migration.owner_id == user.id)

    all_pkgs = list(db.execute(stmt).scalars().all())
    _sync_expiry(db, all_pkgs)

    counts = {"available": 0, "expired": 0, "deleted": 0}
    for pkg in all_pkgs:
        if pkg.status in counts:
            counts[pkg.status] += 1

    filtered = all_pkgs
    if status_filter and status_filter != "all":
        filtered = [p for p in filtered if p.status == status_filter]
    if search:
        term = search.strip().lower()
        filtered = [
            p
            for p in filtered
            if term in p.filename.lower()
            or (p.migration and (term in p.migration.migration_id.lower() or term in p.migration.source_name.lower()))
        ]

    return ExportListResponse(
        items=[_to_export_response(p) for p in filtered],
        counts=counts,
    )


def get_authorized_export(db: Session, *, export_id: str, user: AdminUser) -> ExportPackage:
    stmt = (
        select(ExportPackage)
        .options(selectinload(ExportPackage.migration).selectinload(Migration.configuration))
        .where(ExportPackage.id == export_id)
    )
    pkg = db.execute(stmt).scalar_one_or_none()
    if pkg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export package not found.")
    if user.role != "admin" and pkg.migration.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this export package.")
    _sync_expiry(db, [pkg])
    return pkg


def validate_export_for_download(pkg: ExportPackage) -> Path:
    if pkg.migration.status not in ("completed", "completed_with_errors"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot download an export package for an incomplete or failed migration.",
        )
    if pkg.status == "deleted":
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="This export package has been deleted.")
    if pkg.status == "expired":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This export package has expired. Re-run the migration to generate a fresh package.",
        )

    path = Path(pkg.storage_path).resolve()
    if not path.exists() or not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Export ZIP file is no longer present on storage. Re-run the migration to regenerate it.",
        )
    return path


def delete_export_package(
    db: Session,
    *,
    export_id: str,
    user: AdminUser,
    ip_address: Optional[str] = None,
) -> ExportPackageResponse:
    pkg = get_authorized_export(db, export_id=export_id, user=user)
    if pkg.status == "deleted":
        return _to_export_response(pkg)

    path = Path(pkg.storage_path)
    file_removed = False
    if path.exists() and path.is_file():
        path.unlink(missing_ok=True)
        file_removed = True

    pkg.status = "deleted"
    pkg.deleted_at = _utcnow()
    db.commit()
    db.refresh(pkg)

    record_audit_log(
        db,
        user_id=user.id,
        action="export.deleted",
        resource_type="export_package",
        resource_id=pkg.id,
        ip_address=ip_address,
        metadata={
            "filename": pkg.filename,
            "migration_id": pkg.migration.migration_id if pkg.migration else None,
            "file_removed_from_disk": file_removed,
        },
    )
    return _to_export_response(pkg)
