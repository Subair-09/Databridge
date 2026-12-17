import React from 'react';
import { ChevronDown, ChevronUp, Download, RotateCcw, Trash2 } from 'lucide-react';
import { MigrationStatusBadge } from '../common/Badge';
import { Button } from '../common/Button';
import { MigrationDetails } from './MigrationDetails';
import { formatBytes, formatDateTime, formatNumber } from '../../utils/format';
import type { MigrationRecord } from '../../types';

interface MigrationTableProps {
  items: MigrationRecord[];
  expandedId: string | null;
  onToggleExpand: (id: string) => void;
  onDownload: (exportId: string, filename: string) => void;
  onRetry: (record: MigrationRecord) => void;
  onDelete: (record: MigrationRecord) => void;
  onViewReport: (migrationId: string) => void;
  onViewMonitor: (migrationId: string) => void;
}

export const MigrationTable: React.FC<MigrationTableProps> = ({
  items,
  expandedId,
  onToggleExpand,
  onDownload,
  onRetry,
  onDelete,
  onViewReport,
  onViewMonitor,
}) => (
  <div className="overflow-x-auto">
    <table className="w-full text-sm">
      <thead>
        <tr className="bg-[#F5F8FE] text-left text-xs font-bold text-slate-500 uppercase">
          <th className="py-3.5 px-4">Migration ID</th>
          <th className="py-3.5 px-4">Source Database</th>
          <th className="py-3.5 px-4">Collections</th>
          <th className="py-3.5 px-4">Records (OK / Fail)</th>
          <th className="py-3.5 px-4">Status</th>
          <th className="py-3.5 px-4">Completed At</th>
          <th className="py-3.5 px-4">Package Size</th>
          <th className="py-3.5 px-4 text-right">Actions</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {items.map((m) => {
          const isExpanded = expandedId === m.id;
          const canDownload =
            (m.status === 'completed' || m.status === 'completed_with_errors') &&
            m.export_package?.status === 'available';
          const canRetry = ['failed', 'cancelled', 'completed_with_errors'].includes(m.status);
          const isActive = ['connecting', 'running', 'validating'].includes(m.status);

          return (
            <React.Fragment key={m.id}>
              <tr className="hover:bg-[#F5F8FE]/55 transition-colors">
                <td className="py-3.5 px-4 font-bold text-[#1677F2] whitespace-nowrap">
                  {m.migration_id}
                </td>
                <td className="py-3.5 px-4">
                  <div className="font-bold text-[#10264D]">{m.source_name}</div>
                  {m.masked_source_host && (
                    <div className="text-[11px] text-slate-400">{m.masked_source_host}</div>
                  )}
                </td>
                <td className="py-3.5 px-4 text-slate-600">{m.collections.length}</td>
                <td className="py-3.5 px-4 text-xs">
                  <span className="font-bold text-[#10264D]">
                    {formatNumber(m.exported_documents)}
                  </span>
                  <span className="text-slate-400"> / </span>
                  <span
                    className={
                      m.failed_documents > 0 ? 'font-bold text-[#EF4444]' : 'text-slate-400'
                    }
                  >
                    {formatNumber(m.failed_documents)}
                  </span>
                </td>
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <MigrationStatusBadge status={m.status} />
                </td>
                <td className="py-3.5 px-4 text-xs text-slate-500 whitespace-nowrap">
                  {formatDateTime(m.completed_at || m.created_at)}
                </td>
                <td className="py-3.5 px-4 text-xs font-semibold text-[#10264D] whitespace-nowrap">
                  {m.package_size > 0 ? formatBytes(m.package_size) : '—'}
                </td>
                <td className="py-3.5 px-4 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1.5">
                    {canDownload && m.export_package && (
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<Download className="w-3.5 h-3.5" />}
                        onClick={() =>
                          onDownload(m.export_package!.id, m.export_package!.filename)
                        }
                      >
                        Download ZIP
                      </Button>
                    )}
                    {canRetry && (
                      <Button
                        size="sm"
                        variant="outline"
                        leftIcon={<RotateCcw className="w-3.5 h-3.5" />}
                        onClick={() => onRetry(m)}
                      >
                        Retry
                      </Button>
                    )}
                    {!isActive && (
                      <button
                        type="button"
                        onClick={() => onDelete(m)}
                        title={`Delete migration ${m.migration_id}`}
                        aria-label={`Delete migration ${m.migration_id}`}
                        className="p-2 rounded-lg text-slate-400 hover:text-[#EF4444] hover:bg-red-50 transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => onToggleExpand(m.id)}
                      aria-label={`Toggle details for ${m.migration_id}`}
                      className="p-2 rounded-lg text-slate-500 hover:bg-slate-100"
                    >
                      {isExpanded ? (
                        <ChevronUp className="w-4 h-4" />
                      ) : (
                        <ChevronDown className="w-4 h-4" />
                      )}
                    </button>
                  </div>
                </td>
              </tr>

              {isExpanded && (
                <tr className="bg-[#F5F8FE]/80">
                  <td colSpan={8} className="p-5">
                    <MigrationDetails
                      migration={m}
                      canDownload={canDownload}
                      onDownload={onDownload}
                      onViewReport={onViewReport}
                      onViewMonitor={onViewMonitor}
                    />
                  </td>
                </tr>
              )}
            </React.Fragment>
          );
        })}
      </tbody>
    </table>
  </div>
);
