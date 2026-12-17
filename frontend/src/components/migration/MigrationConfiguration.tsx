import React from 'react';
import { SlidersHorizontal } from 'lucide-react';
import type { MigrationConfigInput } from '../../types';

interface MigrationConfigurationProps {
  config: MigrationConfigInput;
  onChange: (next: MigrationConfigInput) => void;
  onReinspectSchema: () => void;
  isInspecting: boolean;
}

export const MigrationConfiguration: React.FC<MigrationConfigurationProps> = ({
  config,
  onChange,
  onReinspectSchema,
  isInspecting,
}) => {
  const patch = <K extends keyof MigrationConfigInput>(key: K, value: MigrationConfigInput[K]) => {
    onChange({ ...config, [key]: value });
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center">
            <SlidersHorizontal className="w-4.5 h-4.5" />
          </div>
          <div>
            <h2 className="text-base font-extrabold text-[#10264D]">Migration & Transformation Options</h2>
            <p className="text-xs text-slate-500">
              Configure how BSON types, nested documents, arrays, and SQL file splitting behave.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onReinspectSchema}
          disabled={isInspecting}
          className="text-xs font-bold text-[#1677F2] bg-[#EAF3FF] hover:bg-blue-100 px-3.5 py-2 rounded-xl transition-colors disabled:opacity-50"
        >
          {isInspecting ? 'Refreshing Schema...' : 'Refresh Schema Preview'}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        <div>
          <label htmlFor="mapping-strategy" className="block text-xs font-bold text-[#10264D] mb-1.5">
            Mapping Strategy
          </label>
          <select
            id="mapping-strategy"
            value={config.mapping_strategy}
            onChange={(e) => patch('mapping_strategy', e.target.value as MigrationConfigInput['mapping_strategy'])}
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value="relational">Relational (Flatten Nested + Child Tables)</option>
            <option value="flatten">Flattened Columns + JSON Arrays</option>
            <option value="json">Store Nested Objects & Arrays as MySQL JSON</option>
          </select>
        </div>

        <div>
          <label htmlFor="nested-strategy" className="block text-xs font-bold text-[#10264D] mb-1.5">
            Nested Object Handling
          </label>
          <select
            id="nested-strategy"
            value={config.nested_object_strategy || 'flatten'}
            onChange={(e) =>
              patch(
                'nested_object_strategy',
                e.target.value as 'flatten' | 'separate_table' | 'json'
              )
            }
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value="flatten">Flatten into Columns (address_city)</option>
            <option value="separate_table">Separate 1:1 Relational Table</option>
            <option value="json">Store in MySQL JSON Column</option>
          </select>
        </div>

        <div>
          <label htmlFor="handle-arrays" className="block text-xs font-bold text-[#10264D] mb-1.5">
            Array Handling
          </label>
          <select
            id="handle-arrays"
            value={config.handle_arrays}
            onChange={(e) => patch('handle_arrays', e.target.value as 'child_table' | 'json')}
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value="child_table">Normalized Child Tables (Recommended)</option>
            <option value="json">MySQL JSON Column</option>
          </select>
        </div>

        <div>
          <label htmlFor="null-handling" className="block text-xs font-bold text-[#10264D] mb-1.5">
            NULL Handling
          </label>
          <select
            id="null-handling"
            value={config.null_handling}
            onChange={(e) => patch('null_handling', e.target.value as MigrationConfigInput['null_handling'])}
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value="preserve_null">Preserve SQL NULL (Recommended)</option>
            <option value="empty_string">Empty String for Text Columns</option>
            <option value="default_zero">Zero (0) for Numeric Columns</option>
          </select>
        </div>

        <div>
          <label htmlFor="date-conversion" className="block text-xs font-bold text-[#10264D] mb-1.5">
            Date & Time Conversion
          </label>
          <select
            id="date-conversion"
            value={config.date_conversion}
            onChange={(e) => patch('date_conversion', e.target.value as MigrationConfigInput['date_conversion'])}
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value="utc_datetime3">UTC DATETIME(3) (Recommended)</option>
            <option value="iso8601_varchar">ISO-8601 VARCHAR(35)</option>
            <option value="unix_bigint">Unix Milliseconds BIGINT</option>
          </select>
        </div>

        <div>
          <label htmlFor="batch-size" className="block text-xs font-bold text-[#10264D] mb-1.5">
            Extraction Batch Size
          </label>
          <select
            id="batch-size"
            value={config.batch_size}
            onChange={(e) => patch('batch_size', Number(e.target.value))}
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value={250}>250 documents / batch</option>
            <option value={500}>500 documents / batch</option>
            <option value={1000}>1,000 documents / batch (Default)</option>
            <option value={2500}>2,500 documents / batch</option>
            <option value={5000}>5,000 documents / batch</option>
          </select>
        </div>

        <div>
          <label htmlFor="sql-chunk-mb" className="block text-xs font-bold text-[#10264D] mb-1.5">
            SQL File Split Limit (phpMyAdmin Safety)
          </label>
          <select
            id="sql-chunk-mb"
            value={config.sql_chunk_size_mb}
            onChange={(e) => patch('sql_chunk_size_mb', Number(e.target.value))}
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
          >
            <option value={1}>1 MB per SQL file (ultra-strict 2 MB cPanel hosts)</option>
            <option value={2}>2 MB per SQL file (~300 KB as .sql.gz)</option>
            <option value={4}>4 MB per SQL file (~550 KB as .sql.gz — Recommended)</option>
            <option value={8}>8 MB per SQL file (~1.1 MB as .sql.gz)</option>
            <option value={16}>16 MB per SQL file</option>
            <option value={32}>32 MB per SQL file</option>
            <option value={64}>64 MB per SQL file</option>
          </select>
        </div>
      </div>

      {/* Toggle Switches */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-2">
        {(
          [
            ['compress_sql_files', 'Compress SQL Data Files as .sql.gz (cPanel 2 MB Safe)'],
            ['preserve_object_ids', 'Preserve MongoDB ObjectIds as Primary Key'],
            ['convert_nested_documents', 'Flatten Nested Documents into Columns'],
            ['create_primary_keys', 'Generate Primary Keys'],
            ['create_relationships', 'Generate Confirmed Foreign Keys'],
            ['include_original_json', 'Include original_documents.json Archive'],
            ['include_checksums', 'Include SHA-256 File Checksums'],
            ['full_scan', 'Full Collection Scan (Detect All Inconsistent Types)'],
          ] as const
        ).map(([key, label]) => (
          <label
            key={key}
            className="flex items-center justify-between gap-3 p-3 rounded-xl border border-slate-200/80 bg-[#F5F8FE]/50 cursor-pointer hover:bg-[#EAF3FF]/40"
          >
            <span className="text-xs font-semibold text-[#10264D]">{label}</span>
            <input
              type="checkbox"
              checked={Boolean(config[key])}
              onChange={(e) => patch(key, e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-[#1677F2] focus:ring-[#1677F2]"
            />
          </label>
        ))}
      </div>
    </div>
  );
};
