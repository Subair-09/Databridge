from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.admin_user import AdminUser
from app.schemas.dashboard import DashboardActivityResponse, DashboardOverviewResponse
from app.services.dashboard_service import get_dashboard_activity, get_dashboard_overview

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def api_dashboard_overview(
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_dashboard_overview(db, user=user)


@router.get("/activity", response_model=DashboardActivityResponse)
def api_dashboard_activity(
    days: int = Query(default=30, ge=7, le=90),
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_dashboard_activity(db, user=user, days=days)
