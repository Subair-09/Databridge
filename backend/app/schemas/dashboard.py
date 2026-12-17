from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DashboardOverviewResponse(BaseModel):
    total_migrations: int
    successful_migrations: int
    completed_with_errors_migrations: int
    failed_migrations: int
    active_migrations: int
    total_data_exported_bytes: int
    total_records_exported: int
    success_rate_percent: float
    latest_export: Optional[dict[str, Any]] = None
    recent_migrations: list[dict[str, Any]]
    recent_activity: list[dict[str, Any]]
    system_health: dict[str, Any]


class ActivityPoint(BaseModel):
    date: str
    total: int
    successful: int
    failed: int
    records: int


class DashboardActivityResponse(BaseModel):
    days: int
    points: list[ActivityPoint]


class SettingsUpdateRequest(BaseModel):
    session_timeout_minutes: Optional[int] = Field(default=None, ge=5, le=1440)
    export_retention_days: Optional[int] = Field(default=None, ge=1, le=90)
    default_batch_size: Optional[int] = Field(default=None, ge=50, le=50000)
    sql_chunk_size_mb: Optional[int] = Field(default=None, ge=1, le=256)
    default_mapping_strategy: Optional[str] = Field(default=None, pattern="^(relational|flatten|json)$")
    default_export_format: Optional[str] = Field(default=None, pattern="^(mysql_zip)$")
    migration_timeout_seconds: Optional[int] = Field(default=None, ge=60, le=86400)
    login_max_attempts: Optional[int] = Field(default=None, ge=3, le=50)
    include_original_json_default: Optional[bool] = None


class SettingsResponse(BaseModel):
    account: dict[str, Any]
    security: dict[str, Any]
    migration: dict[str, Any]
    system: dict[str, Any]
    recent_audit_logs: list[dict[str, Any]]
