import React, { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  CheckCircle2,
  Database,
  HardDrive,
  History,
  PlusCircle,
  RefreshCw,
  RotateCcw,
  Search,
  Trash2,
  XCircle,
} from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { MetricCard } from '../components/dashboard/MetricCard';
import { MigrationTable } from '../components/history/MigrationTable';
import { Button } from '../components/common/Button';
import { EmptyState } from '../components/common/EmptyState';
import { TableSkeleton } from '../components/common/LoadingSkeleton';
import { Modal } from '../components/common/Modal';
import { useToast } from '../contexts/ToastContext';
import { migrationService } from '../services/migrationService';
import { exportService } from '../services/exportService';
import { formatBytes, formatNumber } from '../utils/format';
import type { MigrationRecord } from '../types';

export const MigrationHistory: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();

  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [statusFilter, setStatusFilter] = useState('all');
  const [databaseFilter, setDatabaseFilter] = useState('all');
  const [dateRange, setDateRange] = useState('all');
  const [page, setPage] = useState(1);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Retry modal state (requires re-entering URI because DataBridge never stores raw URIs)
  const [retryTarget, setRetryTarget] = useState<MigrationRecord | null>(null);
  const [retryUri, setRetryUri] = useState('');
  const [resumeCheckpoint, setResumeCheckpoint] = useState(true);
  const [isRetrying, setIsRetrying] = useState(false);

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState<MigrationRecord | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const computeDateFrom = (): string | undefined => {
    if (dateRange === 'all') return undefined;
    const days = Number(dateRange);
    if (!days) return undefined;
    const dt = new Date();
    dt.setDate(dt.getDate() - days);
    return dt.toISOString();
  };

  const query = useQuery({
    queryKey: ['migrations-history', search, statusFilter, databaseFilter, dateRange, page],
    queryFn: () =>
      migrationService.list({
        search: search.trim() || undefined,
        status: statusFilter,
        database: databaseFilter,
        date_from: computeDateFrom(),
        page,
        page_size: 10,
      }),
  });

  const handleDownload = async (exportId: string, filename: string) => {
    try {
      await exportService.download(exportId, filename);
      addToast({ type: 'success', title: 'Download started', message: filename });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Download failed',
        message: err instanceof Error ? err.message : 'Unable to download ZIP package.',
      });
    }
  };

  const handleRetrySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!retryTarget || !retryUri.trim()) return;
    setIsRetrying(true);
    try {
      await migrationService.retry(retryTarget.migration_id, retryUri.trim(), resumeCheckpoint);
      setRetryUri('');
      const targetCode = retryTarget.migration_id;
      setRetryTarget(null);
      await queryClient.invalidateQueries({ queryKey: ['migrations-history'] });
      addToast({
        type: 'success',
        title: 'Retry started',
        message: `Resuming migration ${targetCode}`,
      });
      navigate(`/migrations/${targetCode}/monitor`);
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Retry failed',
        message: err instanceof Error ? err.message : 'Could not retry migration.',
      });
    } finally {
      setIsRetrying(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      const code = deleteTarget.migration_id;
      await migrationService.remove(code);
      setDeleteTarget(null);
      if (expandedId === deleteTarget.id) setExpandedId(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['migrations-history'] }),
        queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] }),
        queryClient.invalidateQueries({ queryKey: ['dashboard-activity'] }),
        queryClient.invalidateQueries({ queryKey: ['exports-list'] }),
      ]);
      addToast({
        type: 'info',
        title: 'Migration deleted',
        message: `${code} and its associated export package have been removed.`,
      });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Delete failed',
        message: err instanceof Error ? err.message : 'Unable to delete migration.',
      });
    } finally {
      setIsDeleting(false);
    }
  };

  const data = query.data;
  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / 10));
  const summary = data?.summary;
  const successRate =
    summary && summary.total_migrations > 0
      ? `${Math.round((summary.successful / summary.total_migrations) * 1000) / 10}%`
      : '0%';

  return (
    <PageContainer>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center">
            <History className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-2xl font-extrabold text-[#10264D]">Migration History</h1>
            <p className="text-sm text-slate-500">
              View past migrations, inspect validation reports, retry failed jobs, and download ZIP
              packages.
            </p>
          </div>
        </div>

        <Button
          variant="outline"
          leftIcon={<RefreshCw className="w-4 h-4" />}
          onClick={() => query.refetch()}
          isLoading={query.isFetching}
        >
          Refresh
        </Button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Total Migrations"
          value={formatNumber(summary?.total_migrations)}
          tone="blue"
          icon={<Database className="w-5 h-5" />}
        />
        <MetricCard
          label="Successful"
          value={formatNumber(summary?.successful)}
          subtext={successRate}
          tone="green"
          icon={<CheckCircle2 className="w-5 h-5" />}
        />
        <MetricCard
          label="Failed / Errors"
          value={formatNumber(summary?.failed)}
          tone="red"
          icon={<XCircle className="w-5 h-5" />}
        />
        <MetricCard
          label="Total Data Exported"
          value={formatBytes(summary?.total_exported_bytes)}
          tone="purple"
          icon={<HardDrive className="w-5 h-5" />}
        />
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by status"
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border border-slate-200 bg-[#F5F8FE] text-[#10264D]"
          >
            <option value="all">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="connecting">Connecting</option>
            <option value="running">Running</option>
            <option value="validating">Validating</option>
            <option value="completed">Completed</option>
            <option value="completed_with_errors">Completed with Errors</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </select>

          <select
            value={databaseFilter}
            onChange={(e) => {
              setDatabaseFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by database"
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border border-slate-200 bg-[#F5F8FE] text-[#10264D]"
          >
            <option value="all">All Databases</option>
            {(summary?.databases || []).map((dbName) => (
              <option key={dbName} value={dbName}>
                {dbName}
              </option>
            ))}
          </select>

          <select
            value={dateRange}
            onChange={(e) => {
              setDateRange(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by date range"
            className="px-3.5 py-2 text-xs font-semibold rounded-xl border border-slate-200 bg-[#F5F8FE] text-[#10264D]"
          >
            <option value="all">All Time</option>
            <option value="7">Last 7 Days</option>
            <option value="30">Last 30 Days</option>
            <option value="90">Last 90 Days</option>
          </select>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search migration ID or database..."
            className="w-full pl-9 pr-4 py-2 text-xs rounded-xl border border-slate-200 bg-[#F5F8FE] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          />
        </div>
      </div>

      {/* Migrations Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card overflow-hidden">
        {query.isLoading ? (
          <TableSkeleton rows={6} />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No migrations match your filters"
            description="Start a new migration or adjust your search and status filters."
            action={
              <Button
                leftIcon={<PlusCircle className="w-4 h-4" />}
                onClick={() => navigate('/migrations/new')}
              >
                New Migration
              </Button>
            }
          />
        ) : (
          <>
            <MigrationTable
              items={data.items}
              expandedId={expandedId}
              onToggleExpand={(id) => setExpandedId(expandedId === id ? null : id)}
              onDownload={handleDownload}
              onRetry={(m) => {
                setRetryUri('');
                setRetryTarget(m);
              }}
              onDelete={setDeleteTarget}
              onViewReport={(code) => navigate(`/migrations/${code}/report`)}
              onViewMonitor={(code) => navigate(`/migrations/${code}/monitor`)}
            />

            {/* Pagination */}
            <div className="px-5 py-3.5 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
              <span>
                Showing {(page - 1) * 10 + 1}–{Math.min(page * 10, data.total)} of {data.total}{' '}
                migrations
              </span>
              <div className="flex items-center gap-1.5">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <span className="px-3 py-1 font-bold text-[#10264D]">
                  Page {page} / {totalPages}
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Retry Migration Modal */}
      <Modal
        open={Boolean(retryTarget)}
        onClose={() => !isRetrying && setRetryTarget(null)}
        title={`Retry Migration ${retryTarget?.migration_id || ''}`}
        subtitle="Re-enter your read-only MongoDB URI (credentials are never stored permanently)."
      >
        <form onSubmit={handleRetrySubmit} className="space-y-4">
          <div>
            <label htmlFor="retry-uri" className="block text-xs font-bold text-[#10264D] mb-1.5">
              MongoDB Connection URI
            </label>
            <input
              id="retry-uri"
              type="password"
              required
              value={retryUri}
              onChange={(e) => setRetryUri(e.target.value)}
              placeholder="mongodb+srv://username:password@cluster.mongodb.net/"
              className="w-full px-3.5 py-2.5 text-sm font-mono rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#10264D] cursor-pointer">
            <input
              type="checkbox"
              checked={resumeCheckpoint}
              onChange={(e) => setResumeCheckpoint(e.target.checked)}
              className="rounded border-slate-300 text-[#1677F2]"
            />
            Resume from last saved checkpoint if available
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              disabled={isRetrying}
              onClick={() => setRetryTarget(null)}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={isRetrying} leftIcon={<RotateCcw className="w-4 h-4" />}>
              Start Retry
            </Button>
          </div>
        </form>
      </Modal>

      {/* Delete Migration Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => !isDeleting && setDeleteTarget(null)}
        title={`Delete Migration ${deleteTarget?.migration_id || ''}?`}
        subtitle="This permanently deletes the migration record, report, and any generated ZIP package."
        footer={
          <>
            <Button
              variant="outline"
              disabled={isDeleting}
              onClick={() => setDeleteTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              isLoading={isDeleting}
              leftIcon={<Trash2 className="w-4 h-4" />}
              onClick={handleConfirmDelete}
            >
              Delete Migration
            </Button>
          </>
        }
      >
        <p className="text-sm text-slate-600">
          Are you sure you want to permanently delete migration{' '}
          <strong className="text-[#10264D]">{deleteTarget?.migration_id}</strong> (
          <strong className="text-[#10264D]">{deleteTarget?.source_name}</strong>)? Your source
          MongoDB database will not be affected.
        </p>
      </Modal>
    </PageContainer>
  );
};
