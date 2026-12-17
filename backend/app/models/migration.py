from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


MIGRATION_STATUSES = (
    "pending",
    "connecting",
    "running",
    "validating",
    "completed",
    "completed_with_errors",
    "failed",
    "cancelled",
)


class Migration(Base):
    __tablename__ = "migrations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    migration_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    masked_source_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    current_stage: Mapped[str] = mapped_column(String(128), nullable=False, default="Pending")
    current_collection: Mapped[str | None] = mapped_column(String(255), nullable=True)
    current_batch: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    total_documents: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    extracted_documents: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    transformed_documents: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    exported_documents: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    failed_documents: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    skipped_documents: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    package_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    checkpoint_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    owner: Mapped["AdminUser"] = relationship(back_populates="migrations")
    collections: Mapped[list["MigrationCollection"]] = relationship(
        back_populates="migration", cascade="all, delete-orphan"
    )
    configuration: Mapped["MigrationConfiguration | None"] = relationship(
        back_populates="migration", uselist=False, cascade="all, delete-orphan"
    )
    report: Mapped["MigrationReport | None"] = relationship(
        back_populates="migration", uselist=False, cascade="all, delete-orphan"
    )
    export_package: Mapped["ExportPackage | None"] = relationship(
        back_populates="migration", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_migrations_owner_status", "owner_id", "status"),
        Index("ix_migrations_created_desc", "created_at"),
    )


class MigrationCollection(Base):
    __tablename__ = "migration_collections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    migration_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("migrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    database_name: Mapped[str] = mapped_column(String(255), nullable=False)
    collection_name: Mapped[str] = mapped_column(String(255), nullable=False)
    target_table_name: Mapped[str] = mapped_column(String(128), nullable=False)
    document_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    processed_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    exported_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    last_processed_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    migration: Mapped["Migration"] = relationship(back_populates="collections")

    __table_args__ = (
        Index("ix_mig_collections_mig_db_coll", "migration_id", "database_name", "collection_name"),
    )


class MigrationConfiguration(Base):
    __tablename__ = "migration_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    migration_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("migrations.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    batch_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    mapping_strategy: Mapped[str] = mapped_column(String(32), nullable=False, default="relational")
    preserve_object_ids: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    convert_nested_documents: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    handle_arrays: Mapped[str] = mapped_column(String(32), nullable=False, default="child_table")
    create_primary_keys: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    create_relationships: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    null_handling: Mapped[str] = mapped_column(String(32), nullable=False, default="preserve_null")
    date_conversion: Mapped[str] = mapped_column(String(32), nullable=False, default="utc_datetime3")
    sql_chunk_size_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    sql_chunk_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=10000)
    compress_sql_files: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    include_original_json: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    include_checksums: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    schema_mapping_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    migration: Mapped["Migration"] = relationship(back_populates="configuration")
