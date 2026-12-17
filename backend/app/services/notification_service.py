from __future__ import annotations

from typing import Optional

from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from app.models.notification import Notification


def create_notification(
    db: Session,
    *,
    user_id: str,
    title: str,
    message: str,
    level: str = "info",
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    commit: bool = True,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        level=level,
        title=title[:200],
        message=message,
        resource_type=resource_type,
        resource_id=resource_id,
    )
    db.add(notif)
    if commit:
        db.commit()
        db.refresh(notif)
    return notif


def list_user_notifications(
    db: Session,
    *,
    user_id: str,
    limit: int = 20,
) -> dict:
    items = list(
        db.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(desc(Notification.created_at))
            .limit(limit)
        ).scalars().all()
    )
    unread_count = int(
        db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        ).scalar_one()
    )
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "level": n.level,
                "title": n.title,
                "message": n.message,
                "resource_type": n.resource_type,
                "resource_id": n.resource_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


def mark_notification_read(db: Session, *, user_id: str, notification_id: Optional[str] = None) -> None:
    stmt = update(Notification).where(Notification.user_id == user_id)
    if notification_id:
        stmt = stmt.where(Notification.id == notification_id)
    db.execute(stmt.values(is_read=True))
    db.commit()
