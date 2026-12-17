from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class MongoUriRequest(BaseModel):
    uri: str = Field(min_length=10, max_length=2048)


class DiscoverCollectionsRequest(BaseModel):
    uri: str = Field(min_length=10, max_length=2048)
    database_names: list[str] = Field(min_length=1)


class CollectionSelectionItem(BaseModel):
    database_name: str = Field(min_length=1, max_length=255)
    collection_name: str = Field(min_length=1, max_length=255)


class InspectSchemaRequest(BaseModel):
    uri: str = Field(min_length=10, max_length=2048)
    collections: list[CollectionSelectionItem] = Field(min_length=1)
    sample_size: int = Field(default=5000, ge=10, le=100000)
    full_scan: bool = True
    mapping_strategy: Literal["relational", "flatten", "json"] = "relational"
    nested_object_strategy: Literal["flatten", "separate_table", "json"] = "flatten"
    preserve_object_ids: bool = True
    convert_nested_documents: bool = True
    handle_arrays: Literal["child_table", "json"] = "child_table"
    create_primary_keys: bool = True
    create_relationships: bool = True


class CollectionInfo(BaseModel):
    database_name: str
    collection_name: str
    document_count: int
    size_bytes: Optional[int] = None
    avg_obj_size: Optional[int] = None
    capped: bool = False


class DatabaseInfo(BaseModel):
    name: str
    size_on_disk: Optional[int] = None
    empty: bool = False
    collection_count: int = 0
    collections: list[CollectionInfo] = Field(default_factory=list)


class TestConnectionResponse(BaseModel):
    connected: bool
    read_only_verified: bool
    server_version: Optional[str] = None
    deployment_type: str = "standalone"
    snapshot_supported: bool = False
    masked_host: str
    database_count: int = 0
    databases: list[DatabaseInfo] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    message: str


class ColumnMappingSchema(BaseModel):
    name: str
    source_path: str
    bson_types: list[str]
    mysql_type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_unique: bool = False
    is_indexed: bool = False
    is_source_id: bool = False
    default_value: Optional[str] = None
    sample_values: list[Any] = Field(default_factory=list)
    include: bool = True


class RelationshipMappingSchema(BaseModel):
    id: str
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    confidence: Literal["detected", "inferred", "user_confirmed"]
    reason: str
    enabled: bool = False


class TableMappingSchema(BaseModel):
    table_name: str
    source_database: str
    source_collection: str
    is_child_table: bool = False
    parent_table: Optional[str] = None
    array_field_path: Optional[str] = None
    nested_object_path: Optional[str] = None
    estimated_rows: int = 0
    columns: list[ColumnMappingSchema]


class InconsistentFieldInfo(BaseModel):
    database_name: str
    collection_name: str
    field_path: str
    observed_types: list[str]
    resolved_mysql_type: str


class InspectSchemaResponse(BaseModel):
    tables: list[TableMappingSchema]
    relationships: list[RelationshipMappingSchema]
    warnings: list[str] = Field(default_factory=list)
    inconsistent_fields: list[InconsistentFieldInfo] = Field(default_factory=list)
    sampled_documents: int = 0
    consistency_notice: str
