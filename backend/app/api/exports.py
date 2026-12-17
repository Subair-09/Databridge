from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, get_client_ip, get_current_user
from app.core.database import get_db
from app.core.security import create_signed_download_token, decode_token
from app.models.admin_user import AdminUser
from app.schemas.export import ExportListResponse, ExportPackageResponse, SignedDownloadResponse
from app.services.audit_service import record_audit_log
from app.services.export_service import (
    _to_export_response,
    delete_export_package,
    get_authorized_export,
    list_exports,
    validate_export_for_download,
)

router = APIRouter(prefix="/exports", tags=["Export Downloads"])


@router.get("", response_model=ExportListResponse)
def api_list_exports(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_exports(db, user=user, status_filter=status_filter, search=search)


@router.get("/{export_id}", response_model=ExportPackageResponse)
def api_get_export(
    export_id: str,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pkg = get_authorized_export(db, export_id=export_id, user=user)
    return _to_export_response(pkg)


@router.post("/{export_id}/signed-url", response_model=SignedDownloadResponse)
def api_create_signed_download(
    export_id: str,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pkg = get_authorized_export(db, export_id=export_id, user=user)
    validate_export_for_download(pkg)
    token, expires_at = create_signed_download_token(pkg.id, user.id)
    return SignedDownloadResponse(
        download_url=f"/api/exports/{pkg.id}/download?token={token}",
        expires_at=expires_at,
        filename=pkg.filename,
        file_size=pkg.file_size,
        checksum=pkg.checksum,
    )


@router.get("/{export_id}/download")
def api_download_export(
    export_id: str,
    request: Request,
    token: Optional[str] = Query(default=None),
    credentials=Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    user: Optional[AdminUser] = None

    if token:
        try:
            payload = decode_token(token, expected_type="download")
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Signed download link is invalid or has expired.",
            )
        if payload.get("export_id") != export_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Download token mismatch.")
        user = db.get(AdminUser, payload.get("sub"))
    elif credentials and credentials.credentials:
        try:
            payload = decode_token(credentials.credentials, expected_type="access")
            user = db.get(AdminUser, payload.get("sub"))
        except Exception:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token.")
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not authorized.")

    pkg = get_authorized_export(db, export_id=export_id, user=user)
    file_path = validate_export_for_download(pkg)

    pkg.download_count += 1
    pkg.last_downloaded_at = datetime.now(timezone.utc)
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="export.downloaded",
        resource_type="export_package",
        resource_id=pkg.id,
        ip_address=get_client_ip(request),
        metadata={
            "filename": pkg.filename,
            "migration_id": pkg.migration.migration_id if pkg.migration else None,
            "download_count": pkg.download_count,
        },
    )

    return FileResponse(
        path=str(file_path),
        filename=pkg.filename,
        media_type="application/zip",
        headers={
            "X-Content-SHA256": pkg.checksum,
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{export_id}", response_model=ExportPackageResponse)
def api_delete_export(
    export_id: str,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return delete_export_package(
        db,
        export_id=export_id,
        user=user,
        ip_address=get_client_ip(request),
    )
