import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Database } from 'lucide-react';
import { CollectionSelector } from './CollectionSelector';
import { formatBytes, formatNumber } from '../../utils/format';
import type { CollectionSelectionItem, DatabaseInfo } from '../../types';

interface DatabaseSelectorProps {
  databases: DatabaseInfo[];
  selected: CollectionSelectionItem[];
  onChange: (items: CollectionSelectionItem[]) => void;
}

export const DatabaseSelector: React.FC<DatabaseSelectorProps> = ({
  databases,
  selected,
  onChange,
}) => {
  const [expanded, setExpanded] = useState<Record<string, boolean>>(() => {
    const init: Record<string, boolean> = {};
    databases.slice(0, 3).forEach((d) => {
      init[d.name] = true;
    });
    return init;
  });

  const keyOf = (db: string, coll: string) => `${db}::${coll}`;
  const selectedKeys = new Set(selected.map((s) => keyOf(s.database_name, s.collection_name)));

  const allCollections: CollectionSelectionItem[] = databases.flatMap((db) =>
    db.collections.map((c) => ({ database_name: db.name, collection_name: c.collection_name }))
  );

  const allSelected = allCollections.length > 0 && selectedKeys.size === allCollections.length;

  const toggleAllDatabases = () => {
    if (allSelected) {
      onChange([]);
    } else {
      onChange(allCollections);
    }
  };

  const toggleDatabase = (db: DatabaseInfo) => {
    const dbKeys = db.collections.map((c) => keyOf(db.name, c.collection_name));
    const allDbSelected = dbKeys.length > 0 && dbKeys.every((k) => selectedKeys.has(k));

    if (allDbSelected) {
      onChange(selected.filter((s) => s.database_name !== db.name));
    } else {
      const next = selected.filter((s) => s.database_name !== db.name);
      db.collections.forEach((c) =>
        next.push({ database_name: db.name, collection_name: c.collection_name })
      );
      onChange(next);
    }
  };

  const toggleCollection = (dbName: string, collName: string) => {
    const k = keyOf(dbName, collName);
    if (selectedKeys.has(k)) {
      onChange(selected.filter((s) => keyOf(s.database_name, s.collection_name) !== k));
    } else {
      onChange([...selected, { database_name: dbName, collection_name: collName }]);
    }
  };

  const selectedDocCount = databases.reduce((acc, db) => {
    return (
      acc +
      db.collections.reduce((cAcc, c) => {
        return selectedKeys.has(keyOf(db.name, c.collection_name)) ? cAcc + c.document_count : cAcc;
      }, 0)
    );
  }, 0);

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <h2 className="text-base font-extrabold text-[#10264D]">
            Select Databases & Collections
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Expand databases below to select specific collections or migrate all discovered
            collections.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="text-xs font-semibold text-[#10264D] bg-[#EAF3FF] px-3 py-1.5 rounded-xl">
            {selected.length} collection{selected.length === 1 ? '' : 's'} ·{' '}
            {formatNumber(selectedDocCount)} docs
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-bold text-[#10264D] cursor-pointer bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-xl">
            <input
              type="checkbox"
              checked={allSelected}
              onChange={toggleAllDatabases}
              className="rounded border-slate-300 text-[#1677F2] focus:ring-[#1677F2]"
            />
            Select All Databases
          </label>
        </div>
      </div>

      {databases.length === 0 ? (
        <div className="text-center py-10 text-sm text-slate-500">
          No user databases were discovered on this MongoDB instance. Verify the user has read
          permissions.
        </div>
      ) : (
        <div className="space-y-3">
          {databases.map((db) => {
            const isOpen = Boolean(expanded[db.name]);
            const dbColls = db.collections;
            const selectedInDb = dbColls.filter((c) =>
              selectedKeys.has(keyOf(db.name, c.collection_name))
            ).length;
            const allInDb = dbColls.length > 0 && selectedInDb === dbColls.length;
            const totalDbDocs = dbColls.reduce((s, c) => s + c.document_count, 0);

            return (
              <div
                key={db.name}
                className="rounded-xl border border-slate-200/90 overflow-hidden bg-white"
              >
                <div className="flex items-center justify-between gap-3 px-4 py-3.5 bg-[#F5F8FE]/80">
                  <div className="flex items-center gap-3 min-w-0">
                    <button
                      type="button"
                      onClick={() => setExpanded((prev) => ({ ...prev, [db.name]: !prev[db.name] }))}
                      aria-label={`Toggle database ${db.name}`}
                      className="p-1 rounded-lg text-slate-500 hover:bg-white"
                    >
                      {isOpen ? (
                        <ChevronDown className="w-4 h-4" />
                      ) : (
                        <ChevronRight className="w-4 h-4" />
                      )}
                    </button>
                    <input
                      type="checkbox"
                      checked={allInDb}
                      onChange={() => toggleDatabase(db)}
                      aria-label={`Select all collections in ${db.name}`}
                      className="rounded border-slate-300 text-[#1677F2] focus:ring-[#1677F2]"
                    />
                    <Database className="w-4.5 h-4.5 text-[#1677F2] shrink-0" />
                    <div className="min-w-0">
                      <div className="text-sm font-bold text-[#10264D] truncate">{db.name}</div>
                      <div className="text-[11px] text-slate-500">
                        {dbColls.length} collection{dbColls.length === 1 ? '' : 's'} ·{' '}
                        {formatNumber(totalDbDocs)} est. docs
                        {db.size_on_disk ? ` · ${formatBytes(db.size_on_disk)}` : ''}
                      </div>
                    </div>
                  </div>
                  <span className="text-xs font-bold text-[#1677F2] shrink-0">
                    {selectedInDb}/{dbColls.length} selected
                  </span>
                </div>

                {isOpen && (
                  <CollectionSelector
                    databaseName={db.name}
                    collections={dbColls}
                    selectedKeys={selectedKeys}
                    onToggleCollection={toggleCollection}
                  />
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
