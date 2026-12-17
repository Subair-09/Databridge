"""Initial DataBridge schema.

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-12-09 00:00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default="admin"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_admin_users_email", "admin_users", ["email"], unique=True)

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True)

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)

    op.create_table(
        "app_settings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("updated_by", sa.String(36), sa.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_app_settings_key", "app_settings", ["key"], unique=True)

    op.create_table(
        "migrations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("migration_id", sa.String(40), nullable=False, unique=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("masked_source_host", sa.String(255), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("current_stage", sa.String(128), nullable=False, server_default="Pending"),
        sa.Column("current_collection", sa.String(255), nullable=True),
        sa.Column("current_batch", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_percent", sa.Float(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_documents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("extracted_documents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("transformed_documents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("exported_documents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("failed_documents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("skipped_documents", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("package_size", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("celery_task_id", sa.String(128), nullable=True),
        sa.Column("checkpoint_data", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_migrations_migration_id", "migrations", ["migration_id"], unique=True)
    op.create_index("ix_migrations_owner_id", "migrations", ["owner_id"])
    op.create_index("ix_migrations_source_name", "migrations", ["source_name"])
    op.create_index("ix_migrations_status", "migrations", ["status"])
    op.create_index("ix_migrations_owner_status", "migrations", ["owner_id", "status"])
    op.create_index("ix_migrations_created_desc", "migrations", ["created_at"])

    op.create_table(
        "migration_collections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("migration_id", sa.String(36), sa.ForeignKey("migrations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("database_name", sa.String(255), nullable=False),
        sa.Column("collection_name", sa.String(255), nullable=False),
        sa.Column("target_table_name", sa.String(128), nullable=False),
        sa.Column("document_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("processed_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("exported_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("last_processed_id", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
    )
    op.create_index("ix_mig_collections_mig_db_coll", "migration_collections", ["migration_id", "database_name", "collection_name"])

    op.create_table(
        "migration_configurations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("migration_id", sa.String(36), sa.ForeignKey("migrations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("batch_size", sa.Integer(), nullable=False, server_default="1000"),
        sa.Column("mapping_strategy", sa.String(32), nullable=False, server_default="relational"),
        sa.Column("preserve_object_ids", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("convert_nested_documents", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("handle_arrays", sa.String(32), nullable=False, server_default="child_table"),
        sa.Column("create_primary_keys", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("create_relationships", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("null_handling", sa.String(32), nullable=False, server_default="preserve_null"),
        sa.Column("date_conversion", sa.String(32), nullable=False, server_default="utc_datetime3"),
        sa.Column("sql_chunk_size_mb", sa.Integer(), nullable=False, server_default="16"),
        sa.Column("sql_chunk_rows", sa.Integer(), nullable=False, server_default="10000"),
        sa.Column("include_original_json", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("include_checksums", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("schema_mapping_json", sa.JSON(), nullable=True),
    )

    op.create_table(
        "migration_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("migration_id", sa.String(36), sa.ForeignKey("migrations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("validation_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_migration_reports_migration_id", "migration_reports", ["migration_id"], unique=True)

    op.create_table(
        "export_packages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("migration_id", sa.String(36), sa.ForeignKey("migrations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="available"),
        sa.Column("download_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_downloaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_export_packages_migration_id", "export_packages", ["migration_id"], unique=True)
    op.create_index("ix_export_packages_status_expires", "export_packages", ["status", "expires_at"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_resource", "audit_logs", ["resource_type", "resource_id"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level", sa.String(24), nullable=False, server_default="info"),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notifications_user_read", "notifications", ["user_id", "is_read"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("audit_logs")
    op.drop_table("export_packages")
    op.drop_table("migration_reports")
    op.drop_table("migration_configurations")
    op.drop_table("migration_collections")
    op.drop_table("migrations")
    op.drop_table("app_settings")
    op.drop_table("password_reset_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("admin_users")
