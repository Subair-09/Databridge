export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface SessionInfo {
  id: string;
  user_agent?: string | null;
  ip_address?: string | null;
  created_at: string;
  expires_at: string;
  is_current?: boolean;
}

export interface CollectionInfo {
  database_name: string;
  collection_name: string;
  document_count: number;
  size_bytes?: number | null;
  avg_obj_size?: number | null;
  capped: boolean;
}

export interface DatabaseInfo {
  name: string;
  size_on_disk?: number | null;
  empty: boolean;
  collection_count: number;
  collections: CollectionInfo[];
}

export interface TestConnectionResponse {
  connected: boolean;
  read_only_verified: boolean;
  server_version?: string | null;
  deployment_type: string;
  snapshot_supported: boolean;
  masked_host: string;
  database_count: number;
  databases: DatabaseInfo[];
  warnings: string[];
  message: string;
}

export interface ColumnMapping {
  name: string;
  source_path: string;
  bson_types: string[];
  mysql_type: string;
  nullable: boolean;
  is_primary_key: boolean;
  is_unique: boolean;
  is_indexed: boolean;
  is_source_id: boolean;
  default_value?: string | null;
  sample_values: unknown[];
  include: boolean;
}

export interface RelationshipMapping {
  id: string;
  from_table: string;
  from_column: string;
  to_table: string;
  to_column: string;
  confidence: 'detected' | 'inferred' | 'user_confirmed';
  reason: string;
  enabled: boolean;
}

export interface TableMapping {
  table_name: string;
  source_database: string;
  source_collection: string;
  is_child_table: boolean;
  parent_table?: string | null;
  array_field_path?: string | null;
  estimated_rows: number;
  columns: ColumnMapping[];
}

export interface InspectSchemaResponse {
  tables: TableMapping[];
  relationships: RelationshipMapping[];
  warnings: string[];
  sampled_documents: number;
  consistency_notice: string;
}

export interface CollectionSelectionItem {
  database_name: string;
  collection_name: string;
}

export interface MigrationConfigInput {
  batch_size: number;
  mapping_strategy: 'relational' | 'flatten' | 'json';
  nested_object_strategy?: 'flatten' | 'separate_table' | 'json';
  full_scan?: boolean;
  preserve_object_ids: boolean;
  convert_nested_documents: boolean;
  handle_arrays: 'child_table' | 'json';
  create_primary_keys: boolean;
  create_relationships: boolean;
  null_handling: 'preserve_null' | 'empty_string' | 'default_zero';
  date_conversion: 'utc_datetime3' | 'iso8601_varchar' | 'unix_bigint';
  sql_chunk_size_mb: number;
  sql_chunk_rows: number;
  compress_sql_files?: boolean;
  include_original_json: boolean;
  include_checksums: boolean;
  tables?: TableMapping[];
  relationships?: RelationshipMapping[];
}

export interface MigrationCollection {
  id: string;
  database_name: string;
  collection_name: string;
  target_table_name: string;
  document_count: number;
  processed_count: number;
  exported_count: number;
  failed_count: number;
  status: string;
}

export interface ExportSummaryBrief {
  id: string;
  filename: string;
  file_size: number;
  status: string;
  checksum: string;
  expires_at: string;
}

export interface MigrationRecord {
  id: string;
  migration_id: string;
  source_name: string;
  masked_source_host?: string | null;
  status:
    | 'pending'
    | 'connecting'
    | 'running'
    | 'validating'
    | 'completed'
    | 'completed_with_errors'
    | 'failed'
    | 'cancelled';
  current_stage: string;
  current_collection?: string | null;
  current_batch: number;
  progress_percent: number;
  started_at?: string | null;
  completed_at?: string | null;
  total_documents: number;
  extracted_documents: number;
  transformed_documents: number;
  exported_documents: number;
  failed_documents: number;
  skipped_documents: number;
  package_size: number;
  error_summary?: string | null;
  created_at: string;
  collections: MigrationCollection[];
  configuration?: Omit<MigrationConfigInput, 'tables' | 'relationships'> | null;
  export_package?: ExportSummaryBrief | null;
}

export interface PaginatedMigrationsResponse {
  items: MigrationRecord[];
  total: number;
  page: number;
  page_size: number;
  summary: {
    total_migrations: number;
    successful: number;
    failed: number;
    total_exported_bytes: number;
    databases: string[];
  };
}

export interface MigrationProgress {
  migration_id: string;
  source_name: string;
  status: MigrationRecord['status'];
  current_stage: string;
  current_collection?: string | null;
  documents_processed: number;
  total_estimated_documents: number;
  successful_records: number;
  failed_records: number;
  skipped_records: number;
  progress_percent: number;
  current_batch: number;
  elapsed_seconds: number;
  estimated_remaining_seconds?: number | null;
  error_summary?: string | null;
  export_id?: string | null;
  updated_at: string;
}

export interface MigrationReportResponse {
  migration_id: string;
  validation_status: string;
  created_at: string;
  report: {
    migration_id: string;
    source_database: string;
    masked_source_host?: string;
    selected_collections: Array<{
      database_name: string;
      collection_name: string;
      target_table_name: string;
      original_document_count: number;
      extracted_count: number;
      exported_count: number;
      failed_count: number;
    }>;
    counts: {
      original_documents: number;
      extracted_documents: number;
      transformed_documents: number;
      exported_parent_records: number;
      exported_total_sql_rows: number;
      failed_records: number;
      skipped_records: number;
    };
    table_row_counts: Record<string, number>;
    generated_tables: string[];
    generated_sql_files: string[];
    failed_records: Array<{
      database: string;
      collection: string;
      document_id: string;
      table_name: string;
      reason: string;
    }>;
    skipped_records: Array<{
      database: string;
      collection: string;
      document_id: string;
      table_name: string;
      reason: string;
    }>;
    duration_seconds: number;
    package_size_bytes?: number;
    package_filename?: string;
    package_checksum_sha256?: string;
    package_files?: string[];
    validation: {
      validation_status: string;
      scope_disclaimer: string;
      checks: Array<{
        name: string;
        category: string;
        passed: boolean;
        detail: string;
        expected?: number;
        actual?: number;
      }>;
      file_checksums_sha256: Record<string, string>;
      zip_checksum_sha256?: string | null;
      warnings: string[];
      errors: string[];
    };
    warnings: string[];
    errors: string[];
    generated_at: string;
  };
}

export interface ExportPackage {
  id: string;
  migration_id: string;
  migration_code: string;
  source_name: string;
  filename: string;
  file_size: number;
  checksum: string;
  status: 'available' | 'expired' | 'deleted';
  download_count: number;
  last_downloaded_at?: string | null;
  expires_at: string;
  deleted_at?: string | null;
  created_at: string;
  file_exists: boolean;
  includes_original_json: boolean;
  migration_status: string;
}

export interface ExportListResponse {
  items: ExportPackage[];
  counts: {
    available: number;
    expired: number;
    deleted: number;
  };
}

export interface DashboardOverview {
  total_migrations: number;
  successful_migrations: number;
  completed_with_errors_migrations: number;
  failed_migrations: number;
  active_migrations: number;
  total_data_exported_bytes: number;
  total_records_exported: number;
  success_rate_percent: number;
  latest_export?: {
    export_id: string;
    migration_id: string;
    source_name: string;
    filename: string;
    file_size: number;
    created_at: string;
    expires_at: string;
  } | null;
  recent_migrations: Array<{
    id: string;
    migration_id: string;
    source_name: string;
    collections_count: number;
    total_documents: number;
    exported_documents: number;
    failed_documents: number;
    status: MigrationRecord['status'];
    package_size: number;
    created_at: string;
    completed_at?: string | null;
    export_id?: string | null;
  }>;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id?: string | null;
    metadata: Record<string, unknown>;
    created_at: string;
  }>;
  system_health: {
    overall: string;
    version: string;
    environment: string;
    database: { status: string; dialect?: string };
    redis: { status: string; mode?: string; version?: string };
    worker: { status: string; mode?: string };
    storage: { status: string; free_gb: number; total_gb: number; used_percent: number };
  };
}

export interface DashboardActivity {
  days: number;
  points: Array<{
    date: string;
    total: number;
    successful: number;
    failed: number;
    records: number;
  }>;
}

export interface SettingsPayload {
  account: {
    id: string;
    email: string;
    full_name: string;
    role: string;
    last_login_at?: string | null;
  };
  security: {
    session_timeout_minutes: number;
    login_max_attempts: number;
    export_retention_days: number;
    credential_handling: string;
  };
  migration: {
    default_batch_size: number;
    sql_chunk_size_mb: number;
    default_mapping_strategy: 'relational' | 'flatten' | 'json';
    default_export_format: string;
    migration_timeout_seconds: number;
    include_original_json_default: boolean;
  };
  system: DashboardOverview['system_health'];
  recent_audit_logs: Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id?: string | null;
    ip_address?: string | null;
    metadata: Record<string, unknown>;
    created_at: string;
  }>;
}
