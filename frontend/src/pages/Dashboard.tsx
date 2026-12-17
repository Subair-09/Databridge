import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Database,
  Download,
  FileBarChart2,
  HardDrive,
  Info,
  PlusCircle,
  ShieldCheck,
  XCircle,
  Zap,
} from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { MetricCard } from '../components/dashboard/MetricCard';
import { MigrationChart } from '../components/dashboard/MigrationChart';
import { RecentMigrations } from '../components/dashboard/RecentMigrations';
import { Button } from '../components/common/Button';
import { CardGridSkeleton } from '../components/common/LoadingSkeleton';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { dashboardService } from '../services/dashboardService';
import { exportService } from '../services/exportService';
import { formatBytes, formatDateTime, formatNumber } from '../utils/format';

export const Dashboard: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [chartDays, setChartDays] = useState(30);

  const overviewQuery = useQuery({
    queryKey: ['dashboard-overview'],
    queryFn: () => dashboardService.overview(),
    refetchInterval: 15000,
  });

  const activityQuery = useQuery({
    queryKey: ['dashboard-activity', chartDays],
    queryFn: () => dashboardService.activity(chartDays),
  });

  const handleDownload = async (exportId: string, filename: string) => {
    try {
      await exportService.download(exportId, filename);
      addToast({ type: 'success', title: 'Download started', message: filename });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Download failed',
        message: err instanceof Error ? err.message : 'Unable to download export package.',
      });
    }
  };

  const data = overviewQuery.data;
  const firstName = user?.full_name?.split(' ')[0] || 'Admin';
  const healthLoading = overviewQuery.isLoading && !data;
  const healthOnline = data?.system_health?.overall === 'online';

  return (
    <PageContainer>
      {/* Greeting & System Health Pill */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#10264D] tracking-tight">
            Welcome back, {firstName}!
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Migrate your MongoDB data to phpMyAdmin-ready MySQL packages with confidence.
          </p>
        </div>

        <div
          className={`inline-flex items-center gap-3 px-4 py-2.5 rounded-2xl border self-start sm:self-auto ${
            healthLoading
              ? 'bg-slate-50 border-slate-200 text-slate-600'
              : healthOnline
              ? 'bg-emerald-50 border-emerald-200/80 text-emerald-800'
              : 'bg-amber-50 border-amber-200/80 text-amber-800'
          }`}
        >
          <ShieldCheck
            className={`w-5 h-5 shrink-0 ${
              healthLoading
                ? 'text-slate-400 animate-pulse'
                : healthOnline
                ? 'text-[#10B981]'
                : 'text-[#F59E0B]'
            }`}
          />
          <div className="leading-tight">
            <div className="text-xs font-bold">
              {healthLoading
                ? 'Checking System...'
                : healthOnline
                ? 'System Online'
                : 'System Degraded'}
            </div>
            <div className="text-[11px] opacity-80">
              {healthLoading
                ? 'Connecting to services'
                : `DB: ${data?.system_health?.database?.status || 'unknown'} · Queue: ${
                    data?.system_health?.worker?.status || 'unknown'
                  } · Disk: ${data?.system_health?.storage?.free_gb ?? '?'} GB free`}
            </div>
          </div>
        </div>
      </div>

      {/* Summary Metric Cards (Real Backend Data Only) */}
      {overviewQuery.isLoading ? (
        <CardGridSkeleton count={5} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
          <MetricCard
            label="Total Migrations"
            value={formatNumber(data?.total_migrations)}
            subtext={`${data?.success_rate_percent ?? 0}% clean`}
            tone="blue"
            icon={<Database className="w-5 h-5" />}
          />
          <MetricCard
            label="Successful"
            value={formatNumber(data?.successful_migrations)}
            subtext={
              data?.completed_with_errors_migrations
                ? `+${data.completed_with_errors_migrations} w/ errors`
                : 'Validated'
            }
            tone="green"
            icon={<CheckCircle2 className="w-5 h-5" />}
          />
          <MetricCard
            label="Failed"
            value={formatNumber(data?.failed_migrations)}
            tone="red"
            icon={<XCircle className="w-5 h-5" />}
          />
          <MetricCard
            label="Active Migrations"
            value={formatNumber(data?.active_migrations)}
            subtext={data?.active_migrations ? 'In progress' : 'Idle'}
            tone="amber"
            icon={<Activity className="w-5 h-5" />}
          />
          <MetricCard
            label="Total Data Exported"
            value={formatBytes(data?.total_data_exported_bytes)}
            subtext={`${formatNumber(data?.total_records_exported)} rows`}
            tone="purple"
            icon={<HardDrive className="w-5 h-5" />}
          />
        </div>
      )}

      {/* Middle Row: Start New Migration Workflow Banner + Activity Chart */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7 bg-gradient-to-br from-white via-[#F5FAFF] to-[#EAF3FF] rounded-2xl border border-blue-200/70 shadow-card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[#1677F2]">
              <Zap className="w-5 h-5" />
              <h2 className="text-lg font-extrabold text-[#10264D]">Start a New Migration</h2>
            </div>
            <p className="text-sm text-slate-600 mt-1">
              Connect your MongoDB database (read-only), inspect schemas, and generate a validated
              MySQL ZIP export package for cPanel phpMyAdmin.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 my-6">
            {[
              { step: '1', title: 'Connect MongoDB', desc: 'Enter your read-only URI' },
              { step: '2', title: 'Transform Data', desc: 'Map BSON types & tables' },
              { step: '3', title: 'Download MySQL ZIP', desc: 'Import via phpMyAdmin' },
            ].map((item) => (
              <div
                key={item.step}
                className="bg-white/90 rounded-xl border border-blue-100 p-4 text-center shadow-xs"
              >
                <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-[#1677F2] text-white text-xs font-bold mb-2">
                  {item.step}
                </span>
                <div className="text-sm font-bold text-[#10264D]">{item.title}</div>
                <div className="text-xs text-slate-500 mt-0.5">{item.desc}</div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-blue-200/50">
            <span className="text-xs text-slate-600 font-medium">
              Supports MongoDB Atlas, self-hosted clusters, and large batched exports.
            </span>
            <Button
              rightIcon={<ArrowRight className="w-4 h-4" />}
              onClick={() => navigate('/migrations/new')}
            >
              Start Migration
            </Button>
          </div>
        </div>

        <div className="xl:col-span-5">
          <MigrationChart
            data={activityQuery.data}
            days={chartDays}
            onDaysChange={setChartDays}
            isLoading={activityQuery.isLoading}
          />
        </div>
      </div>

      {/* Bottom Row: Recent Migrations + What's Next & Recent Activity */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-8">
          <RecentMigrations
            items={data?.recent_migrations || []}
            onDownload={handleDownload}
          />
        </div>

        <div className="xl:col-span-4 space-y-6">
          {/* Quick Actions / What's Next */}
          <div className="bg-white rounded-2xl border border-slate-200/75 shadow-card p-5 space-y-4">
            <h3 className="text-base font-bold text-[#10264D]">Quick Actions</h3>

            <div className="space-y-3">
              <div className="flex items-center justify-between gap-3 p-3 rounded-xl bg-[#F5F8FE]">
                <div className="min-w-0">
                  <div className="text-xs font-bold text-[#10264D]">Latest Export Package</div>
                  <div className="text-[11px] text-slate-500 truncate">
                    {data?.latest_export
                      ? `${data.latest_export.source_name} (${formatBytes(data.latest_export.file_size)})`
                      : 'No completed exports yet'}
                  </div>
                </div>
                <Button
                  size="sm"
                  disabled={!data?.latest_export}
                  leftIcon={<Download className="w-3.5 h-3.5" />}
                  onClick={() =>
                    data?.latest_export &&
                    handleDownload(data.latest_export.export_id, data.latest_export.filename)
                  }
                >
                  Download
                </Button>
              </div>

              <div className="flex items-center justify-between gap-3 p-3 rounded-xl bg-[#F5F8FE]">
                <div>
                  <div className="text-xs font-bold text-[#10264D]">Review Validation Reports</div>
                  <div className="text-[11px] text-slate-500">Verify record counts & checksums</div>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  leftIcon={<FileBarChart2 className="w-3.5 h-3.5" />}
                  onClick={() =>
                    data?.latest_export
                      ? navigate(`/migrations/${data.latest_export.migration_id}/report`)
                      : navigate('/migrations/history')
                  }
                >
                  Reports
                </Button>
              </div>

              <div className="flex items-center justify-between gap-3 p-3 rounded-xl bg-[#F5F8FE]">
                <div>
                  <div className="text-xs font-bold text-[#10264D]">Start Another Migration</div>
                  <div className="text-[11px] text-slate-500">Connect another MongoDB cluster</div>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  leftIcon={<PlusCircle className="w-3.5 h-3.5" />}
                  onClick={() => navigate('/migrations/new')}
                >
                  New
                </Button>
              </div>
            </div>

            <div className="flex items-center gap-2.5 rounded-xl bg-[#EAF3FF] border border-blue-200/70 px-3.5 py-2.5 text-xs text-[#10264D]">
              <Info className="w-4 h-4 text-[#1677F2] shrink-0" />
              <span>Remember: The original data in MongoDB always remains unchanged.</span>
            </div>
          </div>

          {/* Recent Activity Feed */}
          <div className="bg-white rounded-2xl border border-slate-200/75 shadow-card p-5">
            <h3 className="text-base font-bold text-[#10264D] mb-3">Recent Activity</h3>
            {data?.recent_activity && data.recent_activity.length > 0 ? (
              <ul className="space-y-3">
                {data.recent_activity.slice(0, 5).map((evt) => (
                  <li key={evt.id} className="flex items-start justify-between gap-3 text-xs border-b border-slate-100 pb-2.5 last:border-0 last:pb-0">
                    <div>
                      <span className="font-bold text-[#10264D]">{evt.action}</span>
                      {evt.resource_id && (
                        <span className="text-slate-500"> · {evt.resource_id}</span>
                      )}
                    </div>
                    <span className="text-[11px] text-slate-400 whitespace-nowrap">
                      {formatDateTime(evt.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-500">No audit events recorded yet.</p>
            )}
          </div>
        </div>
      </div>
    </PageContainer>
  );
};
