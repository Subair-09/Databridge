from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ExportPackageResponse(BaseModel):
    id: str
    migration_id: str
    migration_code: str
    source_name: str
    filename: str
    file_size: int
    checksum: str
    status: str
    download_count: int
    last_downloaded_at: Optional[datetime] = None
    expires_at: datetime
    deleted_at: Optional[datetime] = None
    created_at: datetime
    file_exists: bool
    includes_original_json: bool = False
    migration_status: str = "completed"


class ExportListResponse(BaseModel):
    items: list[ExportPackageResponse]
    counts: dict[str, int]


class SignedDownloadResponse(BaseModel):
    download_url: str
    expires_at: datetime
    filename: str
    file_size: int
    checksum: str
