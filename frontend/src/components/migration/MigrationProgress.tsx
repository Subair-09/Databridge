import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  FileBarChart2,
  Layers,
  Loader2,
  StopCircle,
  XCircle,
} from 'lucide-react';
import { MigrationStatusBadge } from '../common/Badge';
import { Button } from '../common/Button';
import { formatDuration, formatNumber } from '../../utils/format';
import type { MigrationProgress as MigrationProgressType } from '../../types';

const STAGES = [
  'Connecting to MongoDB',
  'Inspecting collections',
  'Generating MySQL schema',
  'Extracting documents',
  'Transforming BSON data',
  'Generating SQL data files',
  'Validating exported records',
  'Creating ZIP package',
  'Migration completed',
];

interface MigrationProgressProps {
  progress: MigrationProgressType;
  streamConnected: boolean;
  onCancel?: () => void;
  onDownload?: (exportId: string) => void;
  onViewReport?: () => void;
  isCancelling?: boolean;
}

export const MigrationProgress: React.FC<MigrationProgressProps> = ({
  progress,
  streamConnected,
  onCancel,
  onDownload,
  onViewReport,
  isCancelling,
}) => {
  const isActive = ['pending', 'connecting', 'running', 'validating'].includes(progress.status);
  const canDownload =
    (progress.status === 'completed' || progress.status === 'completed_with_errors') &&
    Boolean(progress.export_id);

  const stageIdx = STAGES.findIndex((s) =>
    progress.current_stage.toLowerCase().includes(s.toLowerCase().split(' ')[0])
  );

  return (
    <div className="space-y-6">
      {/* Hero Progress Card */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 flex-wrap">
              <h2 className="text-xl font-extrabold text-[#10264D]">{progress.migration_id}</h2>
              <MigrationStatusBadge status={progress.status} />
              {isActive && (
                <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-[#1677F2]">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      streamConnected ? 'bg-[#10B981] animate-pulse' : 'bg-amber-400'
                    }`}
                  />
                  {streamConnected ? 'Live SSE stream' : 'Polling status'}
                </span>
              )}
            </div>
            <p className="text-sm text-slate-500 mt-1">
              Source Database: <strong className="text-[#10264D]">{progress.source_name}</strong>
              {progress.current_collection && (
                <span>
                  {' '}
                  · Current Collection:{' '}
                  <code className="font-mono text-xs bg-[#EAF3FF] text-[#1677F2] px-2 py-0.5 rounded">
                    {progress.current_collection}
                  </code>
                </span>
              )}
            </p>
          </div>

          <div className="flex items-center gap-2.5">
            {isActive && onCancel && (
              <Button
                variant="danger"
                size="sm"
                isLoading={isCancelling}
                leftIcon={<StopCircle className="w-4 h-4" />}
                onClick={onCancel}
              >
                Cancel Migration
              </Button>
            )}
            {canDownload && onDownload && progress.export_id && (
              <Button
                size="sm"
                leftIcon={<Download className="w-4 h-4" />}
                onClick={() => onDownload(progress.export_id!)}
              >
                Download ZIP
              </Button>
            )}
            {(progress.status === 'completed' || progress.status === 'completed_with_errors') &&
              onViewReport && (
                <Button
                  size="sm"
                  variant="outline"
                  leftIcon={<FileBarChart2 className="w-4 h-4" />}
                  onClick={onViewReport}
                >
                  View Report
                </Button>
              )}
          </div>
        </div>

        {/* Progress Bar */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-bold">
            <span className="text-[#1677F2] flex items-center gap-2">
              {isActive && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              {progress.current_stage}
            </span>
            <span className="text-[#10264D]">{Math.round(progress.progress_percent)}%</span>
          </div>
          <div className="w-full h-3.5 rounded-full bg-slate-100 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                progress.status === 'failed'
                  ? 'bg-[#EF4444]'
                  : progress.status === 'completed_with_errors'
                  ? 'bg-[#F59E0B]'
                  : progress.status === 'completed'
                  ? 'bg-[#10B981]'
                  : 'bg-gradient-to-r from-[#1677F2] to-[#34D399]'
              }`}
              style={{ width: `${Math.min(100, Math.max(0, progress.progress_percent))}%` }}
            />
          </div>
        </div>

        {/* Live Telemetry Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 pt-2">
          <div className="rounded-xl bg-[#F5F8FE] p-3.5">
            <div className="text-[11px] font-semibold text-slate-500">Processed</div>
            <div className="text-lg font-extrabold text-[#10264D] mt-0.5">
              {formatNumber(progress.documents_processed)}
            </div>
            <div className="text-[11px] text-slate-400">
              of {formatNumber(progress.total_estimated_documents)}
            </div>
          </div>

          <div className="rounded-xl bg-emerald-50/70 p-3.5">
            <div className="text-[11px] font-semibold text-emerald-700">Successful</div>
            <div className="text-lg font-extrabold text-emerald-700 mt-0.5">
              {formatNumber(progress.successful_records)}
            </div>
          </div>

          <div className="rounded-xl bg-red-50/70 p-3.5">
            <div className="text-[11px] font-semibold text-red-700">Failed</div>
            <div className="text-lg font-extrabold text-red-700 mt-0.5">
              {formatNumber(progress.failed_records)}
            </div>
          </div>

          <div className="rounded-xl bg-[#F5F8FE] p-3.5">
            <div className="text-[11px] font-semibold text-slate-500 flex items-center gap-1">
              <Layers className="w-3 h-3" /> Current Batch
            </div>
            <div className="text-lg font-extrabold text-[#10264D] mt-0.5">
              #{progress.current_batch}
            </div>
          </div>

          <div className="rounded-xl bg-[#F5F8FE] p-3.5">
            <div className="text-[11px] font-semibold text-slate-500 flex items-center gap-1">
              <Clock className="w-3 h-3" /> Elapsed
            </div>
            <div className="text-lg font-extrabold text-[#10264D] mt-0.5">
              {formatDuration(progress.elapsed_seconds)}
            </div>
          </div>

          <div className="rounded-xl bg-[#F5F8FE] p-3.5">
            <div className="text-[11px] font-semibold text-slate-500">Est. Remaining</div>
            <div className="text-lg font-extrabold text-[#10264D] mt-0.5">
              {progress.estimated_remaining_seconds != null
                ? formatDuration(progress.estimated_remaining_seconds)
                : isActive
                ? 'Calculating...'
                : 'Done'}
            </div>
          </div>
        </div>

        {progress.error_summary && (
          <div
            role="alert"
            className={`rounded-xl border p-4 text-xs flex items-start gap-2.5 ${
              progress.status === 'completed_with_errors'
                ? 'bg-amber-50 border-amber-200 text-amber-800'
                : 'bg-red-50 border-red-200 text-red-700'
            }`}
          >
            {progress.status === 'completed_with_errors' ? (
              <AlertTriangle className="w-4.5 h-4.5 shrink-0 mt-0.5" />
            ) : (
              <XCircle className="w-4.5 h-4.5 shrink-0 mt-0.5" />
            )}
            <div>
              <strong className="block mb-0.5">
                {progress.status === 'completed_with_errors'
                  ? 'Attention Required'
                  : 'Migration Error'}
              </strong>
              {progress.error_summary}
            </div>
          </div>
        )}
      </div>

      {/* Pipeline Stages Timeline */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6">
        <h3 className="text-sm font-extrabold text-[#10264D] mb-4">Migration Pipeline Stages</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {STAGES.map((stage, idx) => {
            const done =
              progress.status === 'completed' ||
              progress.status === 'completed_with_errors' ||
              (stageIdx > idx && progress.status !== 'failed');
            const current = stageIdx === idx && isActive;
            return (
              <div
                key={stage}
                className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl border text-xs font-semibold ${
                  done
                    ? 'bg-emerald-50/70 border-emerald-200 text-emerald-800'
                    : current
                    ? 'bg-[#EAF3FF] border-blue-300 text-[#1677F2]'
                    : 'bg-slate-50 border-slate-200/70 text-slate-400'
                }`}
              >
                {done ? (
                  <CheckCircle2 className="w-4 h-4 text-[#10B981] shrink-0" />
                ) : current ? (
                  <Loader2 className="w-4 h-4 animate-spin text-[#1677F2] shrink-0" />
                ) : (
                  <span className="w-4 h-4 rounded-full border border-slate-300 shrink-0" />
                )}
                <span>{stage}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
