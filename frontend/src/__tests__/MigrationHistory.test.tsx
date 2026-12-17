import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi } from 'vitest';
import { MigrationHistory } from '../pages/MigrationHistory';
import { ToastProvider } from '../contexts/ToastContext';
import { migrationService } from '../services/migrationService';

vi.mock('../services/migrationService', () => ({
  migrationService: {
    list: vi.fn(),
    retry: vi.fn(),
    remove: vi.fn(),
  },
}));

describe('MigrationHistory', () => {
  it('filters by status, expands migration details, and renders empty state when no results', async () => {
    const user = userEvent.setup();
    const listMock = vi.mocked(migrationService.list);

    listMock.mockImplementation(async (params) => {
      if (params?.status === 'failed') {
        return {
          items: [],
          total: 0,
          page: 1,
          page_size: 10,
          summary: {
            total_migrations: 1,
            successful: 1,
            failed: 0,
            total_exported_bytes: 512000,
            databases: ['school_portal'],
          },
        };
      }
      return {
        items: [
          {
            id: 'mig-uuid-1',
            migration_id: 'MB-20261209-001',
            source_name: 'school_portal',
            masked_source_host: 'cluster0.mongodb.net',
            status: 'completed',
            current_stage: 'Migration completed',
            current_collection: null,
            current_batch: 2,
            progress_percent: 100,
            started_at: '2026-12-09T14:00:00Z',
            completed_at: '2026-12-09T14:02:00Z',
            total_documents: 500,
            extracted_documents: 500,
            transformed_documents: 500,
            exported_documents: 500,
            failed_documents: 0,
            skipped_documents: 0,
            package_size: 512000,
            error_summary: null,
            created_at: '2026-12-09T14:00:00Z',
            collections: [
              {
                id: 'c-1',
                database_name: 'school_portal',
                collection_name: 'students',
                target_table_name: 'students',
                document_count: 500,
                processed_count: 500,
                exported_count: 500,
                failed_count: 0,
                status: 'completed',
              },
            ],
            export_package: {
              id: 'exp-1',
              filename: 'DataBridge_school_portal_MB-20261209-001.zip',
              file_size: 512000,
              status: 'available',
              checksum: 'b'.repeat(64),
              expires_at: '2026-12-16T00:00:00Z',
            },
          },
        ],
        total: 1,
        page: 1,
        page_size: 10,
        summary: {
          total_migrations: 1,
          successful: 1,
          failed: 0,
          total_exported_bytes: 512000,
          databases: ['school_portal'],
        },
      };
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <MemoryRouter>
            <MigrationHistory />
          </MemoryRouter>
        </ToastProvider>
      </QueryClientProvider>
    );

    expect(await screen.findByText('MB-20261209-001')).toBeInTheDocument();

    // Expand row details
    await user.click(screen.getByRole('button', { name: /toggle details for MB-20261209-001/i }));
    expect(await screen.findByText(/migration details/i)).toBeInTheDocument();
    expect(screen.getByText(/students/i)).toBeInTheDocument();

    // Open delete modal and confirm deletion
    const removeMock = vi.mocked(migrationService.remove);
    removeMock.mockResolvedValueOnce({ message: 'Deleted', migration_id: 'MB-20261209-001' });
    await user.click(screen.getByRole('button', { name: /delete migration MB-20261209-001/i }));
    await user.click(await screen.findByRole('button', { name: /^delete migration$/i }));
    await waitFor(() => {
      expect(removeMock).toHaveBeenCalledWith('MB-20261209-001');
    });

    // Filter to failed -> triggers empty state
    await user.selectOptions(screen.getByLabelText(/filter by status/i), 'failed');
    await waitFor(() => {
      expect(screen.getByText(/no migrations match your filters/i)).toBeInTheDocument();
    });
  });
});
