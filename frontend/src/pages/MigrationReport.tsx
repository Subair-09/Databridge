import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  FileCheck2,
  Info,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { useToast } from '../contexts/ToastContext';
import { migrationService } from '../services/migrationService';
import { exportService } from '../services/exportService';
import { formatBytes, formatDateTime, formatDuration, formatNumber } from '../utils/format';

export const MigrationReport: React.FC = () => {
  const { migrationId } = useParams<{ migrationId: string }>();
  const { addToast } = useToast();

  const reportQuery = useQuery({
    queryKey: ['migration-report', migrationId],
    queryFn: () => migrationService.report(migrationId!),
    enabled: Boolean(migrationId),
  });

  const migQuery = useQuery({
    queryKey: ['migration-detail', migrationId],
    queryFn: () => migrationService.get(migrationId!),
    enabled: Boolean(migrationId),
  });

  const handleDownload = async () => {
    const pkg = migQuery.data?.export_package;
    if (!pkg) return;
    try {
      await exportService.download(pkg.id, pkg.filename);
      addToast({ type: 'success', title: 'Download started', message: pkg.filename });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Download failed',
        message: err instanceof Error ? err.message : 'Unable to download ZIP package.',
      });
    }
  };

  if (reportQuery.isLoading) {
    return (
      <PageContainer>
        <div className="bg-white rounded-2xl p-6 space-y-4">
          <LoadingSkeleton className="h-7 w-64" />
          <LoadingSkeleton className="h-32 w-full" />
        </div>
      </PageContainer>
    );
  }

  if (reportQuery.isError || !reportQuery.data) {
    return (
      <PageContainer>
        <Link
          to="/migrations/history"
          className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1677F2] hover:underline"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Migration History
        </Link>
        <div className="bg-white rounded-2xl border border-red-200 p-6 text-sm text-red-700">
          Migration report is not available yet for {migrationId}.
        </div>
      </PageContainer>
    );
  }

  const { validation_status, report } = reportQuery.data;
  const exportPkg = migQuery.data?.export_package;

  return (
    <PageContainer>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/migrations/history"
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1677F2] hover:underline mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Migration History
          </Link>
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-extrabold text-[#10264D]">
              Migration Report — {report.migration_id}
            </h1>
            <Badge
              variant={
                validation_status === 'passed'
                  ? 'success'
                  : validation_status === 'passed_with_warnings'
                  ? 'warning'
                  : 'danger'
              }
            >
              Validation: {validation_status.replace(/_/g, ' ')}
            </Badge>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Source: <strong>{report.source_database}</strong> · Duration:{' '}
            <strong>{formatDuration(report.duration_seconds)}</strong> · Generated:{' '}
            {formatDateTime(report.generated_at)}
          </p>
        </div>

        {exportPkg && exportPkg.status === 'available' && (
          <Button leftIcon={<Download className="w-4 h-4" />} onClick={handleDownload}>
            Download ZIP ({formatBytes(exportPkg.file_size)})
          </Button>
        )}
      </div>

      {/* Count Reconciliation Summary */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {[
          { label: 'Original Source Docs', val: report.counts.original_documents, cls: 'text-[#10264D]' },
          { label: 'Extracted Docs', val: report.counts.extracted_documents, cls: 'text-[#1677F2]' },
          { label: 'Transformed Docs', val: report.counts.transformed_documents, cls: 'text-[#1677F2]' },
          { label: 'Exported Parent Rows', val: report.counts.exported_parent_records, cls: 'text-[#10B981]' },
          { label: 'Total SQL Rows', val: report.counts.exported_total_sql_rows, cls: 'text-[#10264D]' },
          {
            label: 'Failed / Skipped',
            val: report.counts.failed_records + report.counts.skipped_records,
            cls:
              report.counts.failed_records > 0 ? 'text-[#EF4444]' : 'text-slate-500',
          },
        ].map((c) => (
          <div key={c.label} className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-4">
            <div className="text-[11px] font-semibold text-slate-500">{c.label}</div>
            <div className={`text-xl font-extrabold mt-1 ${c.cls}`}>{formatNumber(c.val)}</div>
          </div>
        ))}
      </div>

      {/* Explicit Count vs Content Validation Scope Notice */}
      <div className="rounded-xl bg-[#EAF3FF] border border-blue-200 px-4 py-3 text-xs text-[#10264D] flex items-start gap-2.5">
        <Info className="w-4.5 h-4.5 text-[#1677F2] shrink-0 mt-0.5" />
        <span>{report.validation.scope_disclaimer}</span>
      </div>

      {/* Validation Checks List */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-[#1677F2]" />
          <h2 className="text-base font-extrabold text-[#10264D]">Validation Checks</h2>
        </div>

        <div className="space-y-2.5">
          {report.validation.checks.map((chk) => (
            <div
              key={chk.name}
              className={`flex items-start justify-between gap-4 p-3.5 rounded-xl border text-xs ${
                chk.passed
                  ? 'bg-emerald-50/50 border-emerald-200/70'
                  : 'bg-red-50/60 border-red-200'
              }`}
            >
              <div className="flex items-start gap-2.5">
                {chk.passed ? (
                  <CheckCircle2 className="w-4.5 h-4.5 text-[#10B981] shrink-0 mt-0.5" />
                ) : (
                  <XCircle className="w-4.5 h-4.5 text-[#EF4444] shrink-0 mt-0.5" />
                )}
                <div>
                  <div className="font-bold text-[#10264D]">
                    {chk.name.replace(/_/g, ' ')}{' '}
                    <span className="text-[11px] font-normal text-slate-500">
                      ({chk.category.replace(/_/g, ' ')})
                    </span>
                  </div>
                  <p className="text-slate-600 mt-0.5">{chk.detail}</p>
                </div>
              </div>
              <Badge variant={chk.passed ? 'success' : 'danger'}>
                {chk.passed ? 'Passed' : 'Failed'}
              </Badge>
            </div>
          ))}
        </div>
      </div>

      {/* Collection Breakdown + Generated Artifacts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
          <h3 className="text-sm font-extrabold text-[#10264D]">Collection Extraction Breakdown</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-[#F5F8FE] text-left font-bold text-slate-500">
                  <th className="py-2 px-3">Collection</th>
                  <th className="py-2 px-3">Target Table</th>
                  <th className="py-2 px-3">Extracted</th>
                  <th className="py-2 px-3">Failed</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.selected_collections.map((c) => (
                  <tr key={`${c.database_name}.${c.collection_name}`}>
                    <td className="py-2.5 px-3 font-semibold text-[#10264D]">
                      {c.database_name}.{c.collection_name}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-[#1677F2]">{c.target_table_name}</td>
                    <td className="py-2.5 px-3">{formatNumber(c.extracted_count)}</td>
                    <td className="py-2.5 px-3 text-red-600 font-bold">
                      {formatNumber(c.failed_count)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
          <div className="flex items-center gap-2">
            <FileCheck2 className="w-4.5 h-4.5 text-[#1677F2]" />
            <h3 className="text-sm font-extrabold text-[#10264D]">
              Generated Files & SHA-256 Checksums
            </h3>
          </div>
          {report.package_checksum_sha256 && (
            <div className="p-3 rounded-xl bg-[#F5F8FE] text-xs">
              <div className="font-bold text-[#10264D]">{report.package_filename}</div>
              <div className="font-mono text-[11px] text-slate-500 break-all mt-0.5">
                ZIP SHA-256: {report.package_checksum_sha256}
              </div>
            </div>
          )}
          <ul className="space-y-2 text-xs">
            {report.generated_sql_files.map((fname) => (
              <li key={fname} className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <div className="font-mono font-bold text-[#10264D]">{fname}</div>
                {report.validation.file_checksums_sha256?.[fname] && (
                  <div className="font-mono text-[10px] text-slate-400 break-all">
                    {report.validation.file_checksums_sha256[fname]}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Failed Records Table (if any) */}
      {report.failed_records.length > 0 && (
        <div className="bg-white rounded-2xl border border-red-200 shadow-card p-6 space-y-3">
          <div className="flex items-center gap-2 text-red-700">
            <AlertTriangle className="w-5 h-5" />
            <h3 className="text-sm font-extrabold">
              Failed Records ({report.failed_records.length})
            </h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-red-50 text-left font-bold text-red-700">
                  <th className="py-2 px-3">Collection</th>
                  <th className="py-2 px-3">Document _id</th>
                  <th className="py-2 px-3">Target Table</th>
                  <th className="py-2 px-3">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-red-100">
                {report.failed_records.map((fr, idx) => (
                  <tr key={`${fr.document_id}-${idx}`}>
                    <td className="py-2 px-3">
                      {fr.database}.{fr.collection}
                    </td>
                    <td className="py-2 px-3 font-mono">{fr.document_id}</td>
                    <td className="py-2 px-3 font-mono">{fr.table_name}</td>
                    <td className="py-2 px-3 text-red-700">{fr.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </PageContainer>
  );
};
