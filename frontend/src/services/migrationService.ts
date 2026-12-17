import { apiRequest } from './api';
import type {
  CollectionSelectionItem,
  MigrationConfigInput,
  MigrationProgress,
  MigrationRecord,
  MigrationReportResponse,
  PaginatedMigrationsResponse,
} from '../types';

export const migrationService = {
  async create(payload: {
    uri: string;
    source_name?: string;
    collections: CollectionSelectionItem[];
    configuration: MigrationConfigInput;
    start_immediately?: boolean;
  }): Promise<MigrationRecord> {
    return apiRequest<MigrationRecord>('/migrations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async list(params: {
    search?: string;
    status?: string;
    database?: string;
    date_from?: string;
    date_to?: string;
    page?: number;
    page_size?: number;
  } = {}): Promise<PaginatedMigrationsResponse> {
    const qs = new URLSearchParams();
    if (params.search) qs.set('search', params.search);
    if (params.status && params.status !== 'all') qs.set('status', params.status);
    if (params.database && params.database !== 'all') qs.set('database', params.database);
    if (params.date_from) qs.set('date_from', params.date_from);
    if (params.date_to) qs.set('date_to', params.date_to);
    if (params.page) qs.set('page', String(params.page));
    if (params.page_size) qs.set('page_size', String(params.page_size));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedMigrationsResponse>(`/migrations${suffix}`);
  },

  async get(migrationId: string): Promise<MigrationRecord> {
    return apiRequest<MigrationRecord>(`/migrations/${encodeURIComponent(migrationId)}`);
  },

  async start(migrationId: string, uri?: string): Promise<MigrationRecord> {
    return apiRequest<MigrationRecord>(`/migrations/${encodeURIComponent(migrationId)}/start`, {
      method: 'POST',
      body: JSON.stringify({ uri: uri || null }),
    });
  },

  async cancel(migrationId: string): Promise<MigrationRecord> {
    return apiRequest<MigrationRecord>(`/migrations/${encodeURIComponent(migrationId)}/cancel`, {
      method: 'POST',
    });
  },

  async retry(migrationId: string, uri: string, resumeFromCheckpoint = true): Promise<MigrationRecord> {
    return apiRequest<MigrationRecord>(`/migrations/${encodeURIComponent(migrationId)}/retry`, {
      method: 'POST',
      body: JSON.stringify({ uri, resume_from_checkpoint: resumeFromCheckpoint }),
    });
  },

  async progress(migrationId: string): Promise<MigrationProgress> {
    return apiRequest<MigrationProgress>(`/migrations/${encodeURIComponent(migrationId)}/progress`);
  },

  async report(migrationId: string): Promise<MigrationReportResponse> {
    return apiRequest<MigrationReportResponse>(`/migrations/${encodeURIComponent(migrationId)}/report`);
  },

  async remove(migrationId: string): Promise<{ message: string; migration_id: string }> {
    return apiRequest<{ message: string; migration_id: string }>(
      `/migrations/${encodeURIComponent(migrationId)}`,
      { method: 'DELETE' }
    );
  },
};
