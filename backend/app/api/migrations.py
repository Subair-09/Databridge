from __future__ import annotations

import asyncio
import json
from datetime import datetime
from queue import Empty
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.database import get_db
from app.core.redis_client import progress_broker
from app.core.security import decode_token
from app.models.admin_user import AdminUser
from app.models.migration import Migration
from app.repositories.migration_repo import get_migration_by_code_or_id, list_migrations_filtered
from app.schemas.migration import (
    CreateMigrationRequest,
    MigrationProgressResponse,
    MigrationReportResponse,
    MigrationResponse,
    PaginatedMigrationsResponse,
    RetryMigrationRequest,
    StartMigrationRequest,
)
from app.services.migration_service import (
    cancel_migration,
    create_migration,
    delete_migration,
    get_migration_progress,
    retry_migration,
    start_migration,
)

router = APIRouter(prefix="/migrations", tags=["Migrations"])


@router.post("", response_model=MigrationResponse, status_code=status.HTTP_201_CREATED)
def api_create_migration(
    payload: CreateMigrationRequest,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    migration = create_migration(db, user=user, payload=payload, ip_address=get_client_ip(request))
    return MigrationResponse.model_validate(migration)


@router.get("", response_model=PaginatedMigrationsResponse)
def api_list_migrations(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    database: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner_filter = None if user.role == "admin" else user.id
    items, total = list_migrations_filtered(
        db,
        owner_id=owner_filter,
        search=search,
        status=status_filter,
        database=database,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )

    # Aggregate summary metrics from real database rows
    all_stmt = select(Migration)
    if owner_filter:
        all_stmt = all_stmt.where(Migration.owner_id == owner_filter)
    all_rows = list(db.execute(all_stmt).scalars().all())
    total_all = len(all_rows)
    successful = sum(1 for r in all_rows if r.status == "completed")
    failed = sum(1 for r in all_rows if r.status in ("failed", "completed_with_errors"))
    total_bytes = sum(int(r.package_size or 0) for r in all_rows)
    databases = sorted({r.source_name for r in all_rows})

    return PaginatedMigrationsResponse(
        items=[MigrationResponse.model_validate(m) for m in items],
        total=total,
        page=page,
        page_size=page_size,
        summary={
            "total_migrations": total_all,
            "successful": successful,
            "failed": failed,
            "total_exported_bytes": total_bytes,
            "databases": databases,
        },
    )


@router.get("/{migration_id}", response_model=MigrationResponse)
def api_get_migration(
    migration_id: str,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    migration = get_migration_by_code_or_id(db, migration_id)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    if user.role != "admin" and migration.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return MigrationResponse.model_validate(migration)


@router.post("/{migration_id}/start", response_model=MigrationResponse)
def api_start_migration(
    migration_id: str,
    payload: StartMigrationRequest = StartMigrationRequest(),
    request: Request = None,  # type: ignore[assignment]
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    migration = start_migration(
        db,
        migration_identifier=migration_id,
        user=user,
        uri_override=payload.uri,
        ip_address=get_client_ip(request) if request else None,
    )
    return MigrationResponse.model_validate(migration)


@router.post("/{migration_id}/cancel", response_model=MigrationResponse)
def api_cancel_migration(
    migration_id: str,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    migration = cancel_migration(
        db,
        migration_identifier=migration_id,
        user=user,
        ip_address=get_client_ip(request),
    )
    return MigrationResponse.model_validate(migration)


@router.delete("/{migration_id}")
def api_delete_migration(
    migration_id: str,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return delete_migration(
        db,
        migration_identifier=migration_id,
        user=user,
        ip_address=get_client_ip(request),
    )


@router.post("/{migration_id}/retry", response_model=MigrationResponse)
def api_retry_migration(
    migration_id: str,
    payload: RetryMigrationRequest,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    migration = retry_migration(
        db,
        migration_identifier=migration_id,
        user=user,
        uri=payload.uri,
        resume_from_checkpoint=payload.resume_from_checkpoint,
        ip_address=get_client_ip(request),
    )
    return MigrationResponse.model_validate(migration)


@router.get("/{migration_id}/progress", response_model=MigrationProgressResponse)
def api_get_progress(
    migration_id: str,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_migration_progress(db, migration_identifier=migration_id, user=user)


@router.get("/{migration_id}/progress/stream")
async def api_stream_progress(
    migration_id: str,
    request: Request,
    token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Server-Sent Events (SSE) endpoint streaming live migration progress updates."""
    raw_token = token
    if not raw_token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token.")
    try:
        decoded = decode_token(raw_token, expected_type="access")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.")

    user = db.get(AdminUser, decoded.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized.")

    initial = get_migration_progress(db, migration_identifier=migration_id, user=user)
    canonical_code = initial.migration_id

    async def event_generator():
        yield f"data: {initial.model_dump_json()}\n\n"
        if initial.status in ("completed", "completed_with_errors", "failed", "cancelled"):
            return

        queue = progress_broker.subscribe_local(canonical_code)
        try:
            idle_ticks = 0
            while True:
                if await request.is_disconnected():
                    break
                try:
                    evt = queue.get_nowait()
                    idle_ticks = 0
                    yield f"data: {json.dumps(evt, default=str)}\n\n"
                    if evt.get("status") in ("completed", "completed_with_errors", "failed", "cancelled"):
                        break
                except Empty:
                    idle_ticks += 1
                    # Also poll Redis/latest cache so separate Celery worker events arrive over SSE
                    latest = progress_broker.get_latest_progress(canonical_code)
                    if latest:
                        yield f"data: {json.dumps(latest, default=str)}\n\n"
                        if latest.get("status") in ("completed", "completed_with_errors", "failed", "cancelled"):
                            break
                    elif idle_ticks % 10 == 0:
                        yield ": keep-alive\n\n"
                    await asyncio.sleep(0.75)
        finally:
            progress_broker.unsubscribe_local(canonical_code, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{migration_id}/report", response_model=MigrationReportResponse)
def api_get_report(
    migration_id: str,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    migration = get_migration_by_code_or_id(db, migration_id)
    if migration is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Migration not found.")
    if user.role != "admin" and migration.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if migration.report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Migration report is not yet available.",
        )
    return MigrationReportResponse(
        migration_id=migration.migration_id,
        validation_status=migration.report.validation_status,
        created_at=migration.report.created_at,
        report=migration.report.report_json,
    )
