from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.core.database import get_db
from app.models.admin_user import AdminUser
from app.schemas.dashboard import SettingsResponse, SettingsUpdateRequest
from app.services.dashboard_service import get_settings_payload, update_settings

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SettingsResponse)
def api_get_settings(
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_settings_payload(db, user=user)


@router.patch("", response_model=SettingsResponse)
def api_update_settings(
    payload: SettingsUpdateRequest,
    request: Request,
    user: AdminUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return update_settings(db, user=user, payload=payload, ip_address=get_client_ip(request))
