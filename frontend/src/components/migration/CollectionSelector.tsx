import React from 'react';
import { Layers } from 'lucide-react';
import { formatBytes, formatNumber } from '../../utils/format';
import type { CollectionInfo } from '../../types';

interface CollectionSelectorProps {
  databaseName: string;
  collections: CollectionInfo[];
  selectedKeys: Set<string>;
  onToggleCollection: (databaseName: string, collectionName: string) => void;
}

export const CollectionSelector: React.FC<CollectionSelectorProps> = ({
  databaseName,
  collections,
  selectedKeys,
  onToggleCollection,
}) => {
  if (collections.length === 0) {
    return (
      <div className="px-6 py-4 text-xs text-slate-500">
        No readable collections in this database.
      </div>
    );
  }

  return (
    <div className="divide-y divide-slate-100">
      {collections.map((coll) => {
        const checked = selectedKeys.has(`${databaseName}::${coll.collection_name}`);
        return (
          <label
            key={coll.collection_name}
            className={`flex items-center justify-between gap-4 px-6 py-3 cursor-pointer transition-colors ${
              checked ? 'bg-[#EAF3FF]/45' : 'hover:bg-slate-50'
            }`}
          >
            <div className="flex items-center gap-3 min-w-0">
              <input
                type="checkbox"
                checked={checked}
                onChange={() => onToggleCollection(databaseName, coll.collection_name)}
                className="rounded border-slate-300 text-[#1677F2] focus:ring-[#1677F2]"
              />
              <Layers className="w-4 h-4 text-slate-400 shrink-0" />
              <span className="text-sm font-semibold text-[#10264D] truncate">
                {coll.collection_name}
              </span>
            </div>
            <div className="flex items-center gap-4 text-xs text-slate-500 shrink-0">
              <span>{formatNumber(coll.document_count)} docs</span>
              {coll.size_bytes != null && (
                <span className="w-20 text-right">{formatBytes(coll.size_bytes)}</span>
              )}
            </div>
          </label>
        );
      })}
    </div>
  );
};
