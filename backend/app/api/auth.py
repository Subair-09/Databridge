from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.database import get_db
from app.models.admin_user import AdminUser, RefreshToken
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SessionInfo,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import (
    authenticate_user,
    change_user_password,
    complete_password_reset,
    initiate_password_reset,
    refresh_access_session,
    revoke_session,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user, access_token, refresh_token, expires_in = authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        remember_me=payload.remember_me,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    user, access_token, refresh_token, expires_in = refresh_access_session(
        db,
        refresh_token=payload.refresh_token,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout")
def logout(
    payload: LogoutRequest,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    revoke_session(
        db,
        user_id=user.id,
        refresh_token=payload.refresh_token,
        ip_address=get_client_ip(request),
    )
    return {"message": "Signed out successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    return initiate_password_reset(db, email=payload.email, ip_address=get_client_ip(request))


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    complete_password_reset(
        db,
        token=payload.token,
        new_password=payload.new_password,
        ip_address=get_client_ip(request),
    )
    return {"message": "Password has been reset successfully. You may now sign in."}


@router.get("/me", response_model=UserResponse)
def get_me(user: AdminUser = Depends(get_current_user)):
    return UserResponse.model_validate(user)


@router.patch("/profile", response_model=UserResponse)
def update_profile(
    payload: UpdateProfileRequest,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.full_name = payload.full_name.strip()
    if payload.email:
        new_email = payload.email.strip().lower()
        if new_email != user.email:
            exists = db.execute(select(AdminUser).where(AdminUser.email == new_email)).scalar_one_or_none()
            if exists:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use.")
            user.email = new_email
    db.commit()
    db.refresh(user)
    record_audit_log(
        db,
        user_id=user.id,
        action="account.profile_updated",
        resource_type="admin_user",
        resource_id=user.id,
        ip_address=get_client_ip(request),
    )
    return UserResponse.model_validate(user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    change_user_password(
        db,
        user=user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=get_client_ip(request),
    )
    return {"message": "Password updated successfully. Please sign in again on other devices."}


@router.get("/sessions", response_model=list[SessionInfo])
def list_sessions(user: AdminUser = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.execute(
        select(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .order_by(desc(RefreshToken.created_at))
    ).scalars().all()
    return [
        SessionInfo(
            id=r.id,
            user_agent=r.user_agent,
            ip_address=r.ip_address,
            created_at=r.created_at,
            expires_at=r.expires_at,
        )
        for r in rows
    ]


@router.delete("/sessions/{session_id}")
def revoke_user_session(
    session_id: str,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    revoke_session(db, user_id=user.id, session_id=session_id, ip_address=get_client_ip(request))
    return {"message": "Session revoked."}
