"""Add compress_sql_files column to migration_configurations.

Revision ID: 0002_add_compress_sql_files
Revises: 0001_initial_schema
Create Date: 2026-12-09 22:45:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_compress_sql_files"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "migration_configurations",
        sa.Column(
            "compress_sql_files",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("migration_configurations", "compress_sql_files")
