from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "DataBridge"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api"
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://localhost:80"

    # Security
    secret_key: str = "change-me-generate-a-64-char-random-secret-key-for-production"
    uri_encryption_key: str = ""
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    login_rate_limit_max_attempts: int = 10
    login_rate_limit_window_seconds: int = 300
    max_concurrent_migrations: int = 3
    signed_download_ttl_seconds: int = 300

    # Initial Admin Bootstrap (only used if DB has zero admin accounts and password is set)
    initial_admin_email: str = ""
    initial_admin_name: str = "Administrator"
    initial_admin_password: str = ""

    # PostgreSQL Application Database
    database_url: str = "sqlite:///./databridge_local.db"

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    use_local_background_runner: bool = False

    # Storage & Export defaults
    export_storage_dir: str = "./storage/exports"
    temp_work_dir: str = "./storage/tmp"
    default_export_retention_days: int = 7
    default_batch_size: int = 1000
    default_sql_chunk_mb: int = 16
    default_migration_timeout_seconds: int = 3600
    phpmyadmin_warning_mb: int = 32

    # MongoDB Source Safety Timeouts
    mongo_connect_timeout_ms: int = 10000
    mongo_socket_timeout_ms: int = 30000
    mongo_server_selection_timeout_ms: int = 10000

    @field_validator("access_token_expire_minutes")
    @classmethod
    def validate_token_minutes(cls, v: int) -> int:
        return max(5, min(v, 1440))

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def export_dir_path(self) -> Path:
        p = Path(self.export_storage_dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def temp_dir_path(self) -> Path:
        p = Path(self.temp_work_dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def resolved_fernet_key(self) -> bytes:
        if self.uri_encryption_key:
            return self.uri_encryption_key.encode("utf-8")
        digest = hashlib.sha256(f"databridge-uri-key:{self.secret_key}".encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)


@lru_cache
def get_settings() -> Settings:
    return Settings()
