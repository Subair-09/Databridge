from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.admin_user import AdminUser
from app.services.notification_service import list_user_notifications, mark_notification_read

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def api_list_notifications(
    limit: int = Query(default=20, ge=1, le=50),
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_user_notifications(db, user_id=user.id, limit=limit)


@router.post("/mark-read")
def api_mark_all_read(
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mark_notification_read(db, user_id=user.id)
    return {"message": "All notifications marked as read."}


@router.post("/{notification_id}/read")
def api_mark_one_read(
    notification_id: str,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mark_notification_read(db, user_id=user.id, notification_id=notification_id)
    return {"message": "Notification marked as read."}
