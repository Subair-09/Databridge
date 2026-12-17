import React from 'react';
import { Download, Eye, FileBarChart2 } from 'lucide-react';
import { Button } from '../common/Button';
import { formatDuration, formatNumber } from '../../utils/format';
import type { MigrationRecord } from '../../types';

interface MigrationDetailsProps {
  migration: MigrationRecord;
  canDownload: boolean;
  onDownload: (exportId: string, filename: string) => void;
  onViewReport: (migrationId: string) => void;
  onViewMonitor: (migrationId: string) => void;
}

export const MigrationDetails: React.FC<MigrationDetailsProps> = ({
  migration: m,
  canDownload,
  onDownload,
  onViewReport,
  onViewMonitor,
}) => {
  const durationSec =
    m.started_at && m.completed_at
      ? (new Date(m.completed_at).getTime() - new Date(m.started_at).getTime()) / 1000
      : null;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 bg-white rounded-xl border border-blue-100 p-5">
      <div className="space-y-2 text-xs">
        <div className="font-extrabold text-[#10264D] text-sm">Migration Details</div>
        <div className="flex justify-between gap-2">
          <span className="text-slate-500">Source Database</span>
          <span className="font-bold text-[#10264D]">{m.source_name}</span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-slate-500">Collections</span>
          <span className="font-bold text-[#10264D] text-right">
            {m.collections.map((c) => c.collection_name).join(', ')}
          </span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-slate-500">Total Source Docs</span>
          <span className="font-bold text-[#10264D]">{formatNumber(m.total_documents)}</span>
        </div>
        <div className="flex justify-between gap-2">
          <span className="text-slate-500">Duration</span>
          <span className="font-bold text-[#10264D]">
            {durationSec != null ? formatDuration(durationSec) : '—'}
          </span>
        </div>
      </div>

      <div className="space-y-2.5 text-xs">
        <div className="font-extrabold text-[#10264D] text-sm">Progress Summary</div>
        <div className="flex items-center gap-2">
          <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${
                m.status === 'failed'
                  ? 'bg-[#EF4444]'
                  : m.status === 'completed_with_errors'
                  ? 'bg-[#F59E0B]'
                  : 'bg-[#10B981]'
              }`}
              style={{ width: `${Math.round(m.progress_percent)}%` }}
            />
          </div>
          <span className="font-bold text-[#10264D]">{Math.round(m.progress_percent)}%</span>
        </div>
        <div className="text-slate-600">
          Stage: <strong>{m.current_stage}</strong>
        </div>
        {m.error_summary && (
          <div className="text-red-600 bg-red-50 rounded-lg p-2">{m.error_summary}</div>
        )}
      </div>

      <div className="space-y-2.5 text-xs flex flex-col justify-between">
        <div>
          <div className="font-extrabold text-[#10264D] text-sm mb-1.5">Export & Report</div>
          <p className="text-slate-500">
            {m.export_package
              ? `${m.export_package.filename} (${m.export_package.status})`
              : 'No export archive generated for this run.'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 pt-2">
          {canDownload && m.export_package && (
            <Button
              size="sm"
              leftIcon={<Download className="w-3.5 h-3.5" />}
              onClick={() => onDownload(m.export_package!.id, m.export_package!.filename)}
            >
              Download ZIP
            </Button>
          )}
          {(m.status === 'completed' || m.status === 'completed_with_errors') && (
            <Button
              size="sm"
              variant="outline"
              leftIcon={<FileBarChart2 className="w-3.5 h-3.5" />}
              onClick={() => onViewReport(m.migration_id)}
            >
              View Report
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<Eye className="w-3.5 h-3.5" />}
            onClick={() => onViewMonitor(m.migration_id)}
          >
            Live Monitor
          </Button>
        </div>
      </div>
    </div>
  );
};
