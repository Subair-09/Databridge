import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi } from 'vitest';
import { DownloadCentre } from '../pages/DownloadCentre';
import { ToastProvider } from '../contexts/ToastContext';
import { exportService } from '../services/exportService';

vi.mock('../services/exportService', () => ({
  exportService: {
    list: vi.fn(),
    download: vi.fn(),
    remove: vi.fn(),
  },
}));

describe('DownloadCentre', () => {
  it('renders available packages, triggers download, and switches tabs to empty expired state', async () => {
    const user = userEvent.setup();
    const listMock = vi.mocked(exportService.list);
    const dlMock = vi.mocked(exportService.download);

    listMock.mockImplementation(async (params) => {
      if (params?.status === 'expired') {
        return { items: [], counts: { available: 1, expired: 0, deleted: 0 } };
      }
      return {
        counts: { available: 1, expired: 0, deleted: 0 },
        items: [
          {
            id: 'exp-1',
            migration_id: 'm-1',
            migration_code: 'MB-20261209-001',
            source_name: 'school_portal',
            filename: 'DataBridge_school_portal_MB-20261209-001.zip',
            file_size: 204800,
            checksum: 'a'.repeat(64),
            status: 'available',
            download_count: 0,
            expires_at: '2026-12-16T00:00:00Z',
            created_at: '2026-12-09T14:00:00Z',
            file_exists: true,
            includes_original_json: true,
            migration_status: 'completed',
          },
        ],
      };
    });
    dlMock.mockResolvedValueOnce(undefined);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <MemoryRouter>
            <DownloadCentre />
          </MemoryRouter>
        </ToastProvider>
      </QueryClientProvider>
    );

    expect(await screen.findByText('MB-20261209-001')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^download$/i }));
    await waitFor(() => {
      expect(dlMock).toHaveBeenCalledWith('exp-1', 'DataBridge_school_portal_MB-20261209-001.zip');
    });

    await user.click(screen.getByRole('button', { name: /expired files/i }));
    expect(await screen.findByText(/no expired export packages/i)).toBeInTheDocument();
  });
});
