from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    needs_rehash,
    rate_limiter,
    sha256_hex,
    verify_password,
)
from app.models.admin_user import AdminUser, PasswordResetToken, RefreshToken
from app.services.audit_service import record_audit_log


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    remember_me: bool,
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> tuple[AdminUser, str, str, int]:
    settings = get_settings()
    normalized_email = email.strip().lower()
    rate_key = f"login:{ip_address or 'unknown'}:{normalized_email}"
    allowed, retry_after = rate_limiter.check_and_record(
        rate_key,
        settings.login_rate_limit_max_attempts,
        settings.login_rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Please wait {retry_after} seconds and try again.",
        )

    user = db.execute(select(AdminUser).where(AdminUser.email == normalized_email)).scalar_one_or_none()
    now = _utcnow()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive. Contact your administrator.",
        )

    if user.locked_until and _as_aware_utc(user.locked_until) > now:
        remaining = int((_as_aware_utc(user.locked_until) - now).total_seconds())
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Account temporarily locked after repeated failures. Try again in {max(1, remaining)} seconds.",
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=15)
        db.commit()
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.login_failed",
            resource_type="admin_user",
            resource_id=user.id,
            ip_address=ip_address,
            metadata={"failed_attempts": user.failed_login_attempts},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )

    # Successful login
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    rate_limiter.reset(rate_key)

    access_token, expires_in = create_access_token(subject=user.id, role=user.role)
    refresh_token, refresh_exp = create_refresh_token(subject=user.id, remember_me=remember_me)

    session_row = RefreshToken(
        user_id=user.id,
        token_hash=sha256_hex(refresh_token),
        user_agent=(user_agent or "")[:512],
        ip_address=ip_address,
        expires_at=refresh_exp,
    )
    db.add(session_row)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        user_id=user.id,
        action="auth.login",
        resource_type="session",
        resource_id=session_row.id,
        ip_address=ip_address,
        metadata={"remember_me": remember_me},
    )

    return user, access_token, refresh_token, expires_in


def refresh_access_session(
    db: Session,
    *,
    refresh_token: str,
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> tuple[AdminUser, str, str, int]:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid or expired.",
        )

    token_hash = sha256_hex(refresh_token)
    session_row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()
    now = _utcnow()

    if (
        session_row is None
        or session_row.revoked_at is not None
        or _as_aware_utc(session_row.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or been revoked. Please sign in again.",
        )

    user = db.get(AdminUser, payload["sub"])
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is no longer active.",
        )

    # Rotate refresh token
    session_row.revoked_at = now
    new_access, expires_in = create_access_token(subject=user.id, role=user.role)
    new_refresh, new_exp = create_refresh_token(subject=user.id, remember_me=False)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=sha256_hex(new_refresh),
            user_agent=(user_agent or session_row.user_agent or "")[:512],
            ip_address=ip_address or session_row.ip_address,
            expires_at=new_exp,
        )
    )
    db.commit()
    return user, new_access, new_refresh, expires_in


def revoke_session(
    db: Session,
    *,
    user_id: str,
    refresh_token: Optional[str] = None,
    session_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    now = _utcnow()
    if refresh_token:
        row = db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.token_hash == sha256_hex(refresh_token),
            )
        ).scalar_one_or_none()
        if row and row.revoked_at is None:
            row.revoked_at = now
    elif session_id:
        row = db.execute(
            select(RefreshToken).where(
                RefreshToken.id == session_id,
                RefreshToken.user_id == user_id,
            )
        ).scalar_one_or_none()
        if row and row.revoked_at is None:
            row.revoked_at = now
    else:
        rows = db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
        ).scalars().all()
        for row in rows:
            row.revoked_at = now

    db.commit()
    record_audit_log(
        db,
        user_id=user_id,
        action="auth.logout",
        resource_type="session",
        resource_id=session_id,
        ip_address=ip_address,
    )


def initiate_password_reset(db: Session, *, email: str, ip_address: Optional[str]) -> dict:
    """Create a short-lived password reset token without leaking whether an email exists."""
    normalized = email.strip().lower()
    user = db.execute(select(AdminUser).where(AdminUser.email == normalized)).scalar_one_or_none()
    if user and user.is_active:
        raw_token = secrets.token_urlsafe(32)
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=sha256_hex(raw_token),
            expires_at=_utcnow() + timedelta(minutes=30),
        )
        db.add(reset_row)
        db.commit()
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.password_reset_requested",
            resource_type="admin_user",
            resource_id=user.id,
            ip_address=ip_address,
        )
    return {
        "message": (
            "If an account exists for that email address, a password reset request has been logged. "
            "Configure an SMTP provider or run the CLI reset utility on the server to complete recovery."
        )
    }


def complete_password_reset(
    db: Session,
    *,
    token: str,
    new_password: str,
    ip_address: Optional[str],
) -> None:
    token_hash = sha256_hex(token)
    reset_row = db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    ).scalar_one_or_none()
    now = _utcnow()

    if (
        reset_row is None
        or reset_row.used_at is not None
        or _as_aware_utc(reset_row.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is invalid or has expired.",
        )

    user = db.get(AdminUser, reset_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account unavailable.")

    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    reset_row.used_at = now

    # Revoke active sessions after password reset
    sessions = db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
    ).scalars().all()
    for s in sessions:
        s.revoked_at = now
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="auth.password_reset_completed",
        resource_type="admin_user",
        resource_id=user.id,
        ip_address=ip_address,
    )


def change_user_password(
    db: Session,
    *,
    user: AdminUser,
    current_password: str,
    new_password: str,
    ip_address: Optional[str],
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if current_password == new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from the current password.",
        )
    user.password_hash = hash_password(new_password)
    # Revoke other sessions on password change
    now = _utcnow()
    sessions = db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
    ).scalars().all()
    for s in sessions:
        s.revoked_at = now
    db.commit()
    record_audit_log(
        db,
        user_id=user.id,
        action="auth.password_changed",
        resource_type="admin_user",
        resource_id=user.id,
        ip_address=ip_address,
    )
