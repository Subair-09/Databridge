import React, { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { MigrationProgress } from '../components/migration/MigrationProgress';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { useMigrationProgress } from '../hooks/useMigrationProgress';
import { useToast } from '../contexts/ToastContext';
import { migrationService } from '../services/migrationService';
import { exportService } from '../services/exportService';

export const MigrationMonitor: React.FC = () => {
  const { migrationId } = useParams<{ migrationId: string }>();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { progress, error, connected } = useMigrationProgress(migrationId);
  const [cancelling, setCancelling] = useState(false);

  const handleCancel = async () => {
    if (!migrationId) return;
    setCancelling(true);
    try {
      await migrationService.cancel(migrationId);
      addToast({ type: 'info', title: 'Cancellation requested', message: 'Stopping migration safely.' });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Unable to cancel',
        message: err instanceof Error ? err.message : 'Request failed.',
      });
    } finally {
      setCancelling(false);
    }
  };

  const handleDownload = async (exportId: string) => {
    try {
      await exportService.download(exportId, `${migrationId || 'DataBridge'}.zip`);
      addToast({ type: 'success', title: 'Download started', message: 'Your MySQL ZIP package is downloading.' });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Download failed',
        message: err instanceof Error ? err.message : 'Unable to download ZIP package.',
      });
    }
  };

  return (
    <PageContainer>
      <div className="flex items-center justify-between">
        <div>
          <Link
            to="/migrations/history"
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1677F2] hover:underline mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Migration History
          </Link>
          <h1 className="text-2xl font-extrabold text-[#10264D]">Migration Live Monitor</h1>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 border border-red-200 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {!progress ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <LoadingSkeleton className="h-6 w-48" />
          <LoadingSkeleton className="h-4 w-full" />
          <LoadingSkeleton className="h-24 w-full" />
        </div>
      ) : (
        <MigrationProgress
          progress={progress}
          streamConnected={connected}
          onCancel={handleCancel}
          isCancelling={cancelling}
          onDownload={handleDownload}
          onViewReport={() => navigate(`/migrations/${progress.migration_id}/report`)}
        />
      )}
    </PageContainer>
  );
};
