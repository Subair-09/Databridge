import React from 'react';
import { CheckCircle2, Database, FileArchive, ShieldCheck, Table2 } from 'lucide-react';
import { formatBytes, formatNumber } from '../../utils/format';
import type {
  CollectionSelectionItem,
  DatabaseInfo,
  MigrationConfigInput,
  RelationshipMapping,
  TableMapping,
} from '../../types';

interface MigrationSummaryProps {
  maskedHost: string;
  databases: DatabaseInfo[];
  selectedCollections: CollectionSelectionItem[];
  tables: TableMapping[];
  relationships: RelationshipMapping[];
  config: MigrationConfigInput;
}

export const MigrationSummary: React.FC<MigrationSummaryProps> = ({
  maskedHost,
  databases,
  selectedCollections,
  tables,
  relationships,
  config,
}) => {
  const keySet = new Set(selectedCollections.map((s) => `${s.database_name}::${s.collection_name}`));
  let estimatedDocs = 0;
  let estimatedBytes = 0;
  databases.forEach((db) =>
    db.collections.forEach((c) => {
      if (keySet.has(`${db.name}::${c.collection_name}`)) {
        estimatedDocs += c.document_count;
        estimatedBytes += c.size_bytes || 0;
      }
    })
  );

  const enabledFks = relationships.filter((r) => r.enabled).length;
  const distinctDbs = Array.from(new Set(selectedCollections.map((c) => c.database_name)));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <Database className="w-5 h-5 text-[#1677F2]" />
            <h3 className="text-base font-extrabold text-[#10264D]">Source & Scope</h3>
          </div>
          <dl className="grid grid-cols-2 gap-y-3 text-xs">
            <dt className="text-slate-500">MongoDB Host</dt>
            <dd className="font-bold text-[#10264D] text-right">{maskedHost}</dd>

            <dt className="text-slate-500">Selected Database(s)</dt>
            <dd className="font-bold text-[#10264D] text-right">{distinctDbs.join(', ')}</dd>

            <dt className="text-slate-500">Selected Collections</dt>
            <dd className="font-bold text-[#10264D] text-right">{selectedCollections.length}</dd>

            <dt className="text-slate-500">Estimated Documents</dt>
            <dd className="font-bold text-[#10264D] text-right">{formatNumber(estimatedDocs)}</dd>

            <dt className="text-slate-500">Estimated Source Size</dt>
            <dd className="font-bold text-[#10264D] text-right">
              {estimatedBytes > 0 ? formatBytes(estimatedBytes) : 'Calculated during extraction'}
            </dd>
          </dl>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <FileArchive className="w-5 h-5 text-[#1677F2]" />
            <h3 className="text-base font-extrabold text-[#10264D]">Output & Configuration</h3>
          </div>
          <dl className="grid grid-cols-2 gap-y-3 text-xs">
            <dt className="text-slate-500">Output Format</dt>
            <dd className="font-bold text-[#10264D] text-right">MySQL utf8mb4 ZIP (phpMyAdmin)</dd>

            <dt className="text-slate-500">Proposed MySQL Tables</dt>
            <dd className="font-bold text-[#10264D] text-right">{tables.length}</dd>

            <dt className="text-slate-500">Enabled Foreign Keys</dt>
            <dd className="font-bold text-[#10264D] text-right">{enabledFks}</dd>

            <dt className="text-slate-500">Mapping Strategy</dt>
            <dd className="font-bold text-[#10264D] text-right capitalize">
              {config.mapping_strategy}
            </dd>

            <dt className="text-slate-500">Batch / SQL Split Size</dt>
            <dd className="font-bold text-[#10264D] text-right">
              {formatNumber(config.batch_size)} docs / {config.sql_chunk_size_mb} MB
            </dd>

            <dt className="text-slate-500">Original JSON Archive</dt>
            <dd className="font-bold text-[#10264D] text-right">
              {config.include_original_json ? 'Included' : 'Excluded'}
            </dd>
          </dl>
        </div>
      </div>

      {/* Proposed Tables Pill List */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
        <div className="flex items-center gap-2">
          <Table2 className="w-4.5 h-4.5 text-[#1677F2]" />
          <h4 className="text-sm font-extrabold text-[#10264D]">
            MySQL Tables Included in Export ({tables.length})
          </h4>
        </div>
        <div className="flex flex-wrap gap-2">
          {tables.map((t) => (
            <span
              key={t.table_name}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#EAF3FF] text-[#10264D] text-xs font-mono font-bold"
            >
              <CheckCircle2 className="w-3.5 h-3.5 text-[#10B981]" />
              {t.table_name}
              <span className="text-slate-500 font-sans font-normal">
                ({t.columns.filter((c) => c.include).length} cols)
              </span>
            </span>
          ))}
        </div>
      </div>

      <div className="rounded-2xl bg-emerald-50 border border-emerald-200/80 px-5 py-4 flex items-center gap-3 text-xs text-emerald-900">
        <ShieldCheck className="w-6 h-6 text-[#10B981] shrink-0" />
        <div>
          <strong className="block text-sm">Your MongoDB source data is completely safe</strong>
          DataBridge extracts documents strictly via read-only cursors and packages MySQL SQL files
          for you to download and import into cPanel phpMyAdmin.
        </div>
      </div>
    </div>
  );
};
