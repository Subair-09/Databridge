from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.migration import Migration


def get_migration_by_code_or_id(db: Session, identifier: str) -> Optional[Migration]:
    stmt = (
        select(Migration)
        .options(
            selectinload(Migration.collections),
            selectinload(Migration.configuration),
            selectinload(Migration.export_package),
            selectinload(Migration.report),
        )
        .where(or_(Migration.migration_id == identifier, Migration.id == identifier))
    )
    return db.execute(stmt).scalar_one_or_none()


def list_migrations_filtered(
    db: Session,
    *,
    owner_id: Optional[str] = None,
    search: Optional[str] = None,
    status: Optional[str] = None,
    database: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 10,
) -> tuple[list[Migration], int]:
    base_stmt = select(Migration)
    if owner_id is not None:
        base_stmt = base_stmt.where(Migration.owner_id == owner_id)
    if status and status != "all":
        base_stmt = base_stmt.where(Migration.status == status)
    if database and database != "all":
        base_stmt = base_stmt.where(Migration.source_name.ilike(f"%{database}%"))
    if search:
        term = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Migration.migration_id.ilike(term),
                Migration.source_name.ilike(term),
                Migration.masked_source_host.ilike(term),
            )
        )
    if date_from:
        base_stmt = base_stmt.where(Migration.created_at >= date_from)
    if date_to:
        base_stmt = base_stmt.where(Migration.created_at <= date_to)

    count_stmt = select(func.count()).select_from(base_stmt.subquery())
    total = int(db.execute(count_stmt).scalar_one())

    items_stmt = (
        base_stmt.options(
            selectinload(Migration.collections),
            selectinload(Migration.configuration),
            selectinload(Migration.export_package),
        )
        .order_by(desc(Migration.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.execute(items_stmt).scalars().all())
    return items, total


def count_active_migrations(db: Session) -> int:
    stmt = select(func.count(Migration.id)).where(
        Migration.status.in_(["connecting", "running", "validating"])
    )
    return int(db.execute(stmt).scalar_one())
