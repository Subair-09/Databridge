import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, GitBranch, Table2 } from 'lucide-react';
import { Badge } from '../common/Badge';
import type { ColumnMapping, RelationshipMapping, TableMapping } from '../../types';

const MYSQL_TYPE_OPTIONS = [
  'CHAR(24)',
  'CHAR(36)',
  'VARCHAR(128)',
  'VARCHAR(255)',
  'VARCHAR(512)',
  'VARCHAR(1024)',
  'TEXT',
  'LONGTEXT',
  'INT',
  'BIGINT',
  'DOUBLE',
  'DECIMAL(38,10)',
  'BOOLEAN',
  'DATETIME(3)',
  'JSON',
  'LONGBLOB',
];

interface SchemaMappingProps {
  tables: TableMapping[];
  relationships: RelationshipMapping[];
  warnings: string[];
  consistencyNotice?: string;
  onTablesChange: (tables: TableMapping[]) => void;
  onRelationshipsChange: (rels: RelationshipMapping[]) => void;
}

export const SchemaMapping: React.FC<SchemaMappingProps> = ({
  tables,
  relationships,
  warnings,
  consistencyNotice,
  onTablesChange,
  onRelationshipsChange,
}) => {
  const [activeTableIdx, setActiveTableIdx] = useState(0);
  const currentTable = tables[activeTableIdx] || tables[0];

  const updateTableName = (idx: number, newName: string) => {
    const cleaned = newName.replace(/[^a-zA-Z0-9_]/g, '_').toLowerCase();
    const oldName = tables[idx].table_name;
    const nextTables = tables.map((t, i) =>
      i === idx
        ? { ...t, table_name: cleaned }
        : t.parent_table === oldName
        ? { ...t, parent_table: cleaned }
        : t
    );
    onTablesChange(nextTables);
    if (oldName !== cleaned) {
      onRelationshipsChange(
        relationships.map((r) => ({
          ...r,
          from_table: r.from_table === oldName ? cleaned : r.from_table,
          to_table: r.to_table === oldName ? cleaned : r.to_table,
        }))
      );
    }
  };

  const updateColumn = (tableIdx: number, colIdx: number, patch: Partial<ColumnMapping>) => {
    const nextTables = tables.map((tbl, ti) => {
      if (ti !== tableIdx) return tbl;
      return {
        ...tbl,
        columns: tbl.columns.map((c, ci) => (ci === colIdx ? { ...c, ...patch } : c)),
      };
    });
    onTablesChange(nextTables);
  };

  const toggleRelationship = (relId: string) => {
    onRelationshipsChange(
      relationships.map((r) => {
        if (r.id !== relId) return r;
        const nextEnabled = !r.enabled;
        return {
          ...r,
          enabled: nextEnabled,
          confidence:
            nextEnabled && r.confidence === 'inferred' ? 'user_confirmed' : r.confidence,
        };
      })
    );
  };

  if (tables.length === 0) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-8 text-center text-sm text-slate-500">
        No schema mapping generated yet. Click "Refresh Schema Preview" to inspect your selected
        collections.
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {consistencyNotice && (
        <div className="rounded-xl bg-amber-50 border border-amber-200/80 px-4 py-3 text-xs text-amber-800 flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
          <span>{consistencyNotice}</span>
        </div>
      )}

      {warnings.length > 0 && (
        <div className="rounded-xl bg-amber-50/70 border border-amber-200 px-4 py-3 text-xs text-amber-800 space-y-1">
          {warnings.map((w, i) => (
            <div key={i}>• {w}</div>
          ))}
        </div>
      )}

      {/* Proposed MySQL Tables & Editable Columns */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Table2 className="w-5 h-5 text-[#1677F2]" />
            <div>
              <h3 className="text-base font-extrabold text-[#10264D]">
                Proposed MySQL Schema Mapping ({tables.length} Table{tables.length === 1 ? '' : 's'})
              </h3>
              <p className="text-xs text-slate-500">
                Inspect and customize target table names, column types, and nullability before
                exporting.
              </p>
            </div>
          </div>
        </div>

        {/* Table Tabs */}
        <div className="flex items-center gap-2 px-6 py-3 bg-[#F5F8FE] border-b border-slate-100 overflow-x-auto">
          {tables.map((t, idx) => (
            <button
              key={`${t.source_database}.${t.source_collection}.${t.table_name}.${idx}`}
              type="button"
              onClick={() => setActiveTableIdx(idx)}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold whitespace-nowrap transition-all flex items-center gap-2 ${
                idx === activeTableIdx
                  ? 'bg-[#1677F2] text-white shadow-sm'
                  : 'bg-white text-[#10264D] border border-slate-200 hover:border-blue-300'
              }`}
            >
              <span>{t.table_name}</span>
              {t.is_child_table && (
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded-md ${
                    idx === activeTableIdx ? 'bg-white/20 text-white' : 'bg-[#EAF3FF] text-[#1677F2]'
                  }`}
                >
                  Child
                </span>
              )}
            </button>
          ))}
        </div>

        {currentTable && (
          <div className="p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-4 bg-slate-50 rounded-xl p-4 border border-slate-200/70">
              <div className="flex items-center gap-3">
                <label htmlFor="target-table-name" className="text-xs font-bold text-slate-600">
                  Target Table Name:
                </label>
                <input
                  id="target-table-name"
                  type="text"
                  value={currentTable.table_name}
                  onChange={(e) => updateTableName(activeTableIdx, e.target.value)}
                  className="px-3 py-1.5 text-sm font-mono font-bold text-[#10264D] bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
                />
              </div>
              <div className="text-xs text-slate-500">
                Source:{' '}
                <strong className="text-[#10264D]">
                  {currentTable.source_database}.{currentTable.source_collection}
                  {currentTable.array_field_path ? ` → [${currentTable.array_field_path}]` : ''}
                </strong>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="bg-[#F5F8FE] text-left font-bold text-slate-500 uppercase">
                    <th className="py-2.5 px-3">Include</th>
                    <th className="py-2.5 px-3">Source Field</th>
                    <th className="py-2.5 px-3">Detected BSON</th>
                    <th className="py-2.5 px-3">MySQL Column</th>
                    <th className="py-2.5 px-3">MySQL Type</th>
                    <th className="py-2.5 px-3">Nullable</th>
                    <th className="py-2.5 px-3">Key</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {currentTable.columns.map((col, colIdx) => (
                    <tr key={`${col.source_path}-${colIdx}`} className="hover:bg-slate-50/70">
                      <td className="py-2.5 px-3">
                        <input
                          type="checkbox"
                          checked={col.include}
                          disabled={col.is_primary_key}
                          onChange={(e) =>
                            updateColumn(activeTableIdx, colIdx, { include: e.target.checked })
                          }
                          aria-label={`Include column ${col.name}`}
                          className="rounded border-slate-300 text-[#1677F2]"
                        />
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-600">{col.source_path}</td>
                      <td className="py-2.5 px-3">
                        <div className="flex flex-wrap gap-1">
                          {col.bson_types.map((bt) => (
                            <span
                              key={bt}
                              className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-semibold text-[11px]"
                            >
                              {bt}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          type="text"
                          value={col.name}
                          disabled={col.is_primary_key}
                          onChange={(e) =>
                            updateColumn(activeTableIdx, colIdx, {
                              name: e.target.value.replace(/[^a-zA-Z0-9_]/g, '_').toLowerCase(),
                            })
                          }
                          className="w-40 px-2.5 py-1 font-mono text-xs rounded-lg border border-slate-200 bg-white disabled:bg-slate-100"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <select
                          value={col.mysql_type}
                          onChange={(e) =>
                            updateColumn(activeTableIdx, colIdx, { mysql_type: e.target.value })
                          }
                          aria-label={`MySQL type for ${col.name}`}
                          className="px-2.5 py-1 font-mono text-xs rounded-lg border border-slate-200 bg-white"
                        >
                          {!MYSQL_TYPE_OPTIONS.includes(col.mysql_type) && (
                            <option value={col.mysql_type}>{col.mysql_type}</option>
                          )}
                          {MYSQL_TYPE_OPTIONS.map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          type="checkbox"
                          checked={col.nullable}
                          disabled={col.is_primary_key}
                          onChange={(e) =>
                            updateColumn(activeTableIdx, colIdx, { nullable: e.target.checked })
                          }
                          aria-label={`Nullable ${col.name}`}
                          className="rounded border-slate-300 text-[#1677F2]"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        {col.is_primary_key ? (
                          <Badge variant="info">PK</Badge>
                        ) : col.is_unique ? (
                          <Badge variant="neutral">UNIQUE</Badge>
                        ) : col.is_indexed ? (
                          <Badge variant="neutral">IDX</Badge>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Relationships Section (Detected vs Inferred vs User-Confirmed) */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
        <div className="flex items-center gap-2.5">
          <GitBranch className="w-5 h-5 text-[#1677F2]" />
          <div>
            <h3 className="text-base font-extrabold text-[#10264D]">
              Foreign-Key Relationships ({relationships.length})
            </h3>
            <p className="text-xs text-slate-500">
              Inferred cross-collection links are disabled by default until you explicitly confirm
              them.
            </p>
          </div>
        </div>

        {relationships.length === 0 ? (
          <p className="text-xs text-slate-500">
            No foreign-key relationships detected for the selected collections.
          </p>
        ) : (
          <div className="space-y-2.5">
            {relationships.map((rel) => (
              <div
                key={rel.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl border border-slate-200/80 bg-[#F5F8FE]/40"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2 text-xs font-mono font-bold text-[#10264D]">
                    <span>
                      {rel.from_table}.{rel.from_column}
                    </span>
                    <span className="text-[#1677F2]">→</span>
                    <span>
                      {rel.to_table}.{rel.to_column}
                    </span>
                    {rel.confidence === 'detected' && (
                      <Badge variant="success" icon={<CheckCircle2 className="w-3 h-3" />}>
                        Detected
                      </Badge>
                    )}
                    {rel.confidence === 'inferred' && (
                      <Badge variant="warning" icon={<AlertTriangle className="w-3 h-3" />}>
                        Inferred (Needs Review)
                      </Badge>
                    )}
                    {rel.confidence === 'user_confirmed' && (
                      <Badge variant="info" icon={<CheckCircle2 className="w-3 h-3" />}>
                        User Confirmed
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-slate-600">{rel.reason}</p>
                </div>

                <label className="inline-flex items-center gap-2 text-xs font-bold text-[#10264D] shrink-0 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={rel.enabled}
                    onChange={() => toggleRelationship(rel.id)}
                    className="rounded border-slate-300 text-[#1677F2]"
                  />
                  {rel.enabled ? 'Enabled in relationships.sql' : 'Confirm & Enable'}
                </label>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
