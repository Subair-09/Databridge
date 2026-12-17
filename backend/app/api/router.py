from __future__ import annotations

from fastapi import APIRouter

from app.api import auth, dashboard, exports, migrations, mongodb, notifications, settings
from app.core.database import SessionLocal
from app.services.dashboard_service import get_system_health

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(mongodb.router)
api_router.include_router(migrations.router)
api_router.include_router(exports.router)
api_router.include_router(dashboard.router)
api_router.include_router(settings.router)
api_router.include_router(notifications.router)


@api_router.get("/health", tags=["System"])
def health_check():
    db = SessionLocal()
    try:
        return get_system_health(db)
    finally:
        db.close()
