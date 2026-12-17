import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Clock,
  Download,
  FileArchive,
  HelpCircle,
  PlusCircle,
  Search,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { Button } from '../components/common/Button';
import { EmptyState } from '../components/common/EmptyState';
import { TableSkeleton } from '../components/common/LoadingSkeleton';
import { Modal } from '../components/common/Modal';
import { DownloadTable } from '../components/downloads/DownloadTable';
import { ExportDetails } from '../components/downloads/ExportDetails';
import { useToast } from '../contexts/ToastContext';
import { exportService } from '../services/exportService';
import { formatBytes } from '../utils/format';
import type { ExportPackage } from '../types';

type TabKey = 'available' | 'expired' | 'deleted';

export const DownloadCentre: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();

  const [activeTab, setActiveTab] = useState<TabKey>('available');
  const [search, setSearch] = useState('');
  const [inspectTarget, setInspectTarget] = useState<ExportPackage | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ExportPackage | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const query = useQuery({
    queryKey: ['exports-list', activeTab, search],
    queryFn: () =>
      exportService.list({
        status: activeTab,
        search: search.trim() || undefined,
      }),
  });

  const handleDownload = async (pkg: ExportPackage) => {
    try {
      await exportService.download(pkg.id, pkg.filename);
      await queryClient.invalidateQueries({ queryKey: ['exports-list'] });
      addToast({
        type: 'success',
        title: 'Download started',
        message: `${pkg.filename} (${formatBytes(pkg.file_size)})`,
      });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Download unavailable',
        message: err instanceof Error ? err.message : 'Unable to download ZIP package.',
      });
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await exportService.remove(deleteTarget.id);
      setDeleteTarget(null);
      await queryClient.invalidateQueries({ queryKey: ['exports-list'] });
      addToast({
        type: 'info',
        title: 'Export package deleted',
        message: 'File removed from storage and recorded in the audit log.',
      });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Deletion failed',
        message: err instanceof Error ? err.message : 'Unable to delete export package.',
      });
    } finally {
      setIsDeleting(false);
    }
  };

  const counts = query.data?.counts || { available: 0, expired: 0, deleted: 0 };
  const items = query.data?.items || [];

  return (
    <PageContainer>
      {/* Hero Banner matching DataBridge Download Centre mockup */}
      <div className="rounded-2xl bg-gradient-to-r from-[#EAF3FF] via-[#DCEBFF] to-[#CDE2FF] border border-blue-200/80 px-6 py-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-[#1677F2] to-[#082B60] text-white flex items-center justify-center shadow-lg shrink-0">
            <Download className="w-7 h-7" />
          </div>
          <div>
            <h1 className="text-2xl font-extrabold text-[#082B60]">Download Centre</h1>
            <p className="text-sm text-[#10264D]/75 mt-0.5">
              Access, verify, and download your validated MySQL export ZIP packages for cPanel
              phpMyAdmin.
            </p>
          </div>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search migration ID or file..."
            className="w-full pl-9 pr-4 py-2.5 text-xs rounded-xl border border-blue-200 bg-white/95 text-[#10264D] focus:outline-none focus:ring-2 focus:ring-[#1677F2]/30"
          />
        </div>
      </div>

      {/* Tabs: Available Downloads / Expired Files / Deleted Files */}
      <div className="flex flex-wrap items-center gap-2">
        {(
          [
            { key: 'available', label: 'Available Downloads', icon: Download, count: counts.available },
            { key: 'expired', label: 'Expired Files', icon: Clock, count: counts.expired },
            { key: 'deleted', label: 'Deleted Files', icon: Trash2, count: counts.deleted },
          ] as const
        ).map(({ key, label, icon: Icon, count }) => (
          <button
            key={key}
            type="button"
            onClick={() => setActiveTab(key)}
            className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              activeTab === key
                ? 'bg-[#1677F2] text-white shadow-sm'
                : 'bg-white text-[#10264D] border border-slate-200 hover:bg-[#EAF3FF]/50'
            }`}
          >
            <Icon className="w-4 h-4" />
            <span>
              {label} ({count})
            </span>
          </button>
        ))}
      </div>

      {/* Exports Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card overflow-hidden">
        {query.isLoading ? (
          <TableSkeleton rows={5} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<FileArchive className="w-7 h-7" />}
            title={
              activeTab === 'available'
                ? 'No available download packages'
                : activeTab === 'expired'
                ? 'No expired export packages'
                : 'No deleted export packages'
            }
            description={
              activeTab === 'available'
                ? 'Completed migrations appear here with verified MySQL SQL ZIP archives ready for phpMyAdmin import.'
                : activeTab === 'expired'
                ? 'Expired files are automatically removed after the configured retention window. Start a new migration to regenerate.'
                : 'Deleted export archives are logged here for audit transparency.'
            }
            action={
              activeTab === 'available' ? (
                <Button
                  leftIcon={<PlusCircle className="w-4 h-4" />}
                  onClick={() => navigate('/migrations/new')}
                >
                  Start New Migration
                </Button>
              ) : undefined
            }
          />
        ) : (
          <DownloadTable
            items={items}
            onDownload={handleDownload}
            onInspect={setInspectTarget}
            onDelete={setDeleteTarget}
            onRerun={() => navigate('/migrations/new')}
            onViewReport={(code) => navigate(`/migrations/${code}/report`)}
          />
        )}
      </div>

      <ExportDetails
        pkg={inspectTarget}
        onClose={() => setInspectTarget(null)}
        onDownload={handleDownload}
      />

      {/* Bottom 3 Info Cards matching mockup */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="rounded-2xl bg-[#EAF3FF]/75 border border-blue-200/70 p-5 flex items-start gap-3.5">
          <ShieldCheck className="w-7 h-7 text-[#10B981] shrink-0" />
          <div>
            <h3 className="text-sm font-extrabold text-[#10264D]">Your Downloads are Safe</h3>
            <p className="text-xs text-slate-600 mt-1 leading-relaxed">
              Every ZIP export is integrity-checked with SHA-256 checksums and protected by
              authenticated authorization checks.
            </p>
          </div>
        </div>

        <div className="rounded-2xl bg-emerald-50/75 border border-emerald-200/70 p-5 flex flex-col justify-between gap-3">
          <div className="flex items-start gap-3">
            <Clock className="w-6 h-6 text-[#10B981] shrink-0" />
            <div>
              <h3 className="text-sm font-extrabold text-[#10264D]">Need an Expired File Again?</h3>
              <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                Expired packages are permanently cleared for security. Re-run a migration anytime to
                produce a fresh package.
              </p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            className="self-end"
            onClick={() => navigate('/migrations/new')}
          >
            Start New Migration →
          </Button>
        </div>

        <div className="rounded-2xl bg-white border border-slate-200/80 p-5 shadow-card">
          <div className="flex items-center gap-2 mb-2">
            <HelpCircle className="w-4.5 h-4.5 text-[#1677F2]" />
            <h3 className="text-sm font-extrabold text-[#10264D]">How to Import in cPanel</h3>
          </div>
          <ol className="text-xs text-slate-600 space-y-1.5 list-decimal list-inside">
            <li>Create a MySQL database & user in cPanel</li>
            <li>Open phpMyAdmin and select the database</li>
            <li>Import schema.sql first, then data files in order</li>
          </ol>
        </div>
      </div>

      {/* Confirm Delete Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => !isDeleting && setDeleteTarget(null)}
        title="Delete Export Package?"
        subtitle="This permanently deletes the ZIP file from storage and records the deletion in the audit log."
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
              Delete Permanently
            </Button>
          </>
        }
      >
        <p className="text-sm text-slate-600">
          Are you sure you want to delete{' '}
          <strong className="text-[#10264D]">{deleteTarget?.filename}</strong>? You will need to
          re-run the migration if you need this export again.
        </p>
      </Modal>
    </PageContainer>
  );
};
