import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import { MigrationProgress } from '../components/migration/MigrationProgress';

describe('MigrationProgress', () => {
  it('hides Download ZIP button while running and shows it once completed with export_id', async () => {
    const user = userEvent.setup();
    const onDownload = vi.fn();

    const { rerender } = render(
      <MigrationProgress
        streamConnected={true}
        onDownload={onDownload}
        progress={{
          migration_id: 'MB-20261209-001',
          source_name: 'ecommerce_db',
          status: 'running',
          current_stage: 'Extracting documents',
          current_collection: 'ecommerce_db.customers',
          documents_processed: 45,
          total_estimated_documents: 100,
          successful_records: 45,
          failed_records: 0,
          skipped_records: 0,
          progress_percent: 45,
          current_batch: 2,
          elapsed_seconds: 12,
          estimated_remaining_seconds: 15,
          export_id: null,
          updated_at: new Date().toISOString(),
        }}
      />
    );

    expect(screen.getByText('MB-20261209-001')).toBeInTheDocument();
    expect(screen.getByText('45%')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /download zip/i })).not.toBeInTheDocument();

    rerender(
      <MigrationProgress
        streamConnected={false}
        onDownload={onDownload}
        progress={{
          migration_id: 'MB-20261209-001',
          source_name: 'ecommerce_db',
          status: 'completed',
          current_stage: 'Migration completed',
          current_collection: null,
          documents_processed: 100,
          total_estimated_documents: 100,
          successful_records: 100,
          failed_records: 0,
          skipped_records: 0,
          progress_percent: 100,
          current_batch: 4,
          elapsed_seconds: 25,
          estimated_remaining_seconds: 0,
          export_id: 'exp-123',
          updated_at: new Date().toISOString(),
        }}
      />
    );

    const btn = screen.getByRole('button', { name: /download zip/i });
    await user.click(btn);
    expect(onDownload).toHaveBeenCalledWith('exp-123');
  });
});
