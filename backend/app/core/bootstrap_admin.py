"""Bootstrap an initial administrator account without hardcoded credentials.

Usage:
    python -m app.core.bootstrap_admin --email admin@example.com --name "Admin User"
"""
from __future__ import annotations

import argparse
import getpass
import logging
import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.admin_user import AdminUser

logger = logging.getLogger(__name__)


def ensure_initial_admin_from_env(db: Session) -> bool:
    """Create the initial admin ONLY when no admin exists and INITIAL_ADMIN_EMAIL + INITIAL_ADMIN_PASSWORD are set."""
    settings = get_settings()
    if not settings.initial_admin_email or not settings.initial_admin_password:
        return False

    existing_count = db.execute(select(func.count(AdminUser.id))).scalar_one()
    if existing_count > 0:
        return False

    if len(settings.initial_admin_password) < 8:
        logger.warning("INITIAL_ADMIN_PASSWORD must be at least 8 characters; skipping auto-bootstrap.")
        return False

    admin = AdminUser(
        email=settings.initial_admin_email.strip().lower(),
        full_name=settings.initial_admin_name.strip() or "Administrator",
        password_hash=hash_password(settings.initial_admin_password),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    logger.info("Bootstrapped initial administrator account: %s", admin.email)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a DataBridge administrator account.")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--name", default="Administrator", help="Admin display name")
    parser.add_argument("--role", default="admin", choices=["admin", "operator", "viewer"])
    parser.add_argument("--password", default=None, help="Optional password (otherwise prompted securely)")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Admin password (min 8 chars): ")
    if len(password) < 8:
        print("Error: Password must be at least 8 characters.", file=sys.stderr)
        return 1

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        email = args.email.strip().lower()
        existing = db.execute(select(AdminUser).where(AdminUser.email == email)).scalar_one_or_none()
        if existing:
            print(f"Error: User '{email}' already exists.", file=sys.stderr)
            return 1
        user = AdminUser(
            email=email,
            full_name=args.name.strip() or "Administrator",
            password_hash=hash_password(password),
            role=args.role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        print(f"Created {args.role} account: {email}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
