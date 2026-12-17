import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Clock, Download, Eye, PlusCircle } from 'lucide-react';
import { MigrationStatusBadge } from '../common/Badge';
import { EmptyState } from '../common/EmptyState';
import { Button } from '../common/Button';
import { formatDateTime, formatNumber } from '../../utils/format';
import type { DashboardOverview } from '../../types';

interface RecentMigrationsProps {
  items: DashboardOverview['recent_migrations'];
  onDownload: (exportId: string, sourceName: string) => void;
}

export const RecentMigrations: React.FC<RecentMigrationsProps> = ({ items, onDownload }) => {
  const navigate = useNavigate();

  return (
    <div className="bg-white rounded-2xl border border-slate-200/75 shadow-card overflow-hidden">
      <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center">
            <Clock className="w-4.5 h-4.5" />
          </div>
          <h3 className="text-base font-bold text-[#10264D]">Recent Migrations</h3>
        </div>
        <Link
          to="/migrations/history"
          className="text-xs font-bold text-[#1677F2] hover:text-[#1263CC]"
        >
          View All →
        </Link>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title="No migrations yet"
          description="Connect a MongoDB database to extract collections, configure MySQL schemas, and generate your first cPanel-ready ZIP export."
          action={
            <Button
              leftIcon={<PlusCircle className="w-4 h-4" />}
              onClick={() => navigate('/migrations/new')}
            >
              Start Your First Migration
            </Button>
          }
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-[#F5F8FE] text-left text-xs font-bold text-slate-500 uppercase tracking-wider">
                <th className="py-3 px-4">Migration ID</th>
                <th className="py-3 px-4">Database</th>
                <th className="py-3 px-4">Collections</th>
                <th className="py-3 px-4">Records</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((m) => (
                <tr key={m.id} className="hover:bg-[#F5F8FE]/60 transition-colors">
                  <td className="py-3.5 px-4 font-bold text-[#1677F2] whitespace-nowrap">
                    <Link to={`/migrations/${m.migration_id}/monitor`} className="hover:underline">
                      {m.migration_id}
                    </Link>
                  </td>
                  <td className="py-3.5 px-4 font-semibold text-[#10264D]">{m.source_name}</td>
                  <td className="py-3.5 px-4 text-slate-600">{m.collections_count}</td>
                  <td className="py-3.5 px-4 text-slate-600 font-medium">
                    {formatNumber(m.exported_documents || m.total_documents)}
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <MigrationStatusBadge status={m.status} />
                  </td>
                  <td className="py-3.5 px-4 text-xs text-slate-500 whitespace-nowrap">
                    {formatDateTime(m.completed_at || m.created_at)}
                  </td>
                  <td className="py-3.5 px-4 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      {m.export_id && (m.status === 'completed' || m.status === 'completed_with_errors') && (
                        <button
                          type="button"
                          onClick={() => onDownload(m.export_id!, `${m.source_name}.zip`)}
                          title="Download ZIP export"
                          className="p-2 rounded-lg bg-[#EAF3FF] text-[#1677F2] hover:bg-[#1677F2] hover:text-white transition-colors"
                        >
                          <Download className="w-4 h-4" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            m.status === 'completed' || m.status === 'completed_with_errors'
                              ? `/migrations/${m.migration_id}/report`
                              : `/migrations/${m.migration_id}/monitor`
                          )
                        }
                        title="View details"
                        className="p-2 rounded-lg bg-slate-100 text-slate-600 hover:bg-slate-200 transition-colors"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
