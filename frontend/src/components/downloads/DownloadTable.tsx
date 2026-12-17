import React from 'react';
import { Calendar, Download, FileArchive, Info, Trash2 } from 'lucide-react';
import { Badge } from '../common/Badge';
import { Button } from '../common/Button';
import { formatBytes, formatDateTime, formatShortDate } from '../../utils/format';
import type { ExportPackage } from '../../types';

interface DownloadTableProps {
  items: ExportPackage[];
  onDownload: (pkg: ExportPackage) => void;
  onInspect: (pkg: ExportPackage) => void;
  onDelete: (pkg: ExportPackage) => void;
  onRerun: () => void;
  onViewReport: (migrationCode: string) => void;
}

export const DownloadTable: React.FC<DownloadTableProps> = ({
  items,
  onDownload,
  onInspect,
  onDelete,
  onRerun,
  onViewReport,
}) => (
  <div className="overflow-x-auto">
    <table className="w-full text-sm">
      <thead>
        <tr className="bg-[#F5F8FE] text-left text-xs font-bold text-slate-500 uppercase">
          <th className="py-3.5 px-4">Migration ID</th>
          <th className="py-3.5 px-4">Source Database</th>
          <th className="py-3.5 px-4">Export Package</th>
          <th className="py-3.5 px-4">Generated On</th>
          <th className="py-3.5 px-4">Expires On</th>
          <th className="py-3.5 px-4">File Size</th>
          <th className="py-3.5 px-4 text-right">Actions</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {items.map((pkg) => {
          const canDownload =
            pkg.status === 'available' &&
            pkg.file_exists &&
            (pkg.migration_status === 'completed' ||
              pkg.migration_status === 'completed_with_errors');

          return (
            <tr key={pkg.id} className="hover:bg-[#F5F8FE]/60 transition-colors">
              <td className="py-3.5 px-4 font-bold text-[#1677F2] whitespace-nowrap">
                <button
                  type="button"
                  onClick={() => onViewReport(pkg.migration_code)}
                  className="hover:underline"
                >
                  {pkg.migration_code}
                </button>
              </td>
              <td className="py-3.5 px-4">
                <div className="font-bold text-[#10264D]">{pkg.source_name}</div>
                <div className="text-[11px] text-slate-400">Downloads: {pkg.download_count}</div>
              </td>
              <td className="py-3.5 px-4">
                <div className="flex items-center gap-2">
                  <FileArchive className="w-4.5 h-4.5 text-[#1677F2] shrink-0" />
                  <div className="min-w-0">
                    <div className="font-semibold text-[#10264D] text-xs truncate max-w-[260px]">
                      {pkg.filename}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      SQL + Report{pkg.includes_original_json ? ' + Extended JSON' : ''} · SHA-256:{' '}
                      {pkg.checksum.slice(0, 10)}…
                    </div>
                  </div>
                </div>
              </td>
              <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                {formatDateTime(pkg.created_at)}
              </td>
              <td className="py-3.5 px-4 whitespace-nowrap">
                <Badge
                  variant={
                    pkg.status === 'available'
                      ? 'success'
                      : pkg.status === 'expired'
                      ? 'warning'
                      : 'neutral'
                  }
                  icon={<Calendar className="w-3 h-3" />}
                >
                  {formatShortDate(pkg.expires_at)}
                </Badge>
              </td>
              <td className="py-3.5 px-4 text-xs font-bold text-[#10264D] whitespace-nowrap">
                {formatBytes(pkg.file_size)}
              </td>
              <td className="py-3.5 px-4 text-right whitespace-nowrap">
                <div className="inline-flex items-center gap-1.5">
                  {canDownload ? (
                    <Button
                      size="sm"
                      leftIcon={<Download className="w-3.5 h-3.5" />}
                      onClick={() => onDownload(pkg)}
                    >
                      Download
                    </Button>
                  ) : pkg.status === 'expired' ? (
                    <Button size="sm" variant="outline" onClick={onRerun}>
                      Re-run Migration
                    </Button>
                  ) : (
                    <Badge variant="neutral">Unavailable</Badge>
                  )}

                  <button
                    type="button"
                    onClick={() => onInspect(pkg)}
                    title="Inspect package details"
                    aria-label={`Details for ${pkg.filename}`}
                    className="p-2 rounded-lg text-slate-400 hover:text-[#1677F2] hover:bg-[#EAF3FF] transition-colors"
                  >
                    <Info className="w-4 h-4" />
                  </button>

                  {pkg.status !== 'deleted' && (
                    <button
                      type="button"
                      onClick={() => onDelete(pkg)}
                      title="Delete export package"
                      aria-label={`Delete ${pkg.filename}`}
                      className="p-2 rounded-lg text-slate-400 hover:text-[#EF4444] hover:bg-red-50 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  </div>
);
