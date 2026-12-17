from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.mongodb import CollectionSelectionItem, RelationshipMappingSchema, TableMappingSchema


class MigrationConfigInput(BaseModel):
    batch_size: int = Field(default=1000, ge=50, le=50000)
    mapping_strategy: Literal["relational", "flatten", "json"] = "relational"
    preserve_object_ids: bool = True
    convert_nested_documents: bool = True
    handle_arrays: Literal["child_table", "json"] = "child_table"
    create_primary_keys: bool = True
    create_relationships: bool = True
    null_handling: Literal["preserve_null", "empty_string", "default_zero"] = "preserve_null"
    date_conversion: Literal["utc_datetime3", "iso8601_varchar", "unix_bigint"] = "utc_datetime3"
    sql_chunk_size_mb: int = Field(default=4, ge=1, le=256)
    sql_chunk_rows: int = Field(default=10000, ge=100, le=250000)
    compress_sql_files: bool = True
    include_original_json: bool = True
    include_checksums: bool = True
    tables: Optional[list[TableMappingSchema]] = None
    relationships: Optional[list[RelationshipMappingSchema]] = None


class CreateMigrationRequest(BaseModel):
    uri: str = Field(min_length=10, max_length=2048)
    source_name: Optional[str] = Field(default=None, max_length=255)
    collections: list[CollectionSelectionItem] = Field(min_length=1)
    configuration: MigrationConfigInput = Field(default_factory=MigrationConfigInput)
    start_immediately: bool = False


class StartMigrationRequest(BaseModel):
    uri: Optional[str] = Field(default=None, max_length=2048)


class RetryMigrationRequest(BaseModel):
    uri: str = Field(min_length=10, max_length=2048)
    resume_from_checkpoint: bool = True


class MigrationCollectionResponse(BaseModel):
    id: str
    database_name: str
    collection_name: str
    target_table_name: str
    document_count: int
    processed_count: int
    exported_count: int
    failed_count: int
    status: str

    model_config = {"from_attributes": True}


class MigrationConfigResponse(BaseModel):
    batch_size: int
    mapping_strategy: str
    preserve_object_ids: bool
    convert_nested_documents: bool
    handle_arrays: str
    create_primary_keys: bool
    create_relationships: bool
    null_handling: str
    date_conversion: str
    sql_chunk_size_mb: int
    sql_chunk_rows: int
    compress_sql_files: bool = True
    include_original_json: bool
    include_checksums: bool

    model_config = {"from_attributes": True}


class ExportSummaryBrief(BaseModel):
    id: str
    filename: str
    file_size: int
    status: str
    checksum: str
    expires_at: datetime

    model_config = {"from_attributes": True}


class MigrationResponse(BaseModel):
    id: str
    migration_id: str
    source_name: str
    masked_source_host: Optional[str] = None
    status: str
    current_stage: str
    current_collection: Optional[str] = None
    current_batch: int
    progress_percent: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    total_documents: int
    extracted_documents: int
    transformed_documents: int
    exported_documents: int
    failed_documents: int
    skipped_documents: int
    package_size: int
    error_summary: Optional[str] = None
    created_at: datetime
    collections: list[MigrationCollectionResponse] = Field(default_factory=list)
    configuration: Optional[MigrationConfigResponse] = None
    export_package: Optional[ExportSummaryBrief] = None

    model_config = {"from_attributes": True}


class PaginatedMigrationsResponse(BaseModel):
    items: list[MigrationResponse]
    total: int
    page: int
    page_size: int
    summary: dict[str, Any]


class MigrationProgressResponse(BaseModel):
    migration_id: str
    source_name: str
    status: str
    current_stage: str
    current_collection: Optional[str] = None
    documents_processed: int
    total_estimated_documents: int
    successful_records: int
    failed_records: int
    skipped_records: int
    progress_percent: float
    current_batch: int
    elapsed_seconds: float
    estimated_remaining_seconds: Optional[float] = None
    error_summary: Optional[str] = None
    export_id: Optional[str] = None
    updated_at: datetime


class MigrationReportResponse(BaseModel):
    migration_id: str
    validation_status: str
    created_at: datetime
    report: dict[str, Any]
