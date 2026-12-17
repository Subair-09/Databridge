import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  KeyRound,
  Save,
  Server,
  Settings as SettingsIcon,
  Shield,
  Sliders,
  Trash2,
  User as UserIcon,
} from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { Button } from '../components/common/Button';
import { Badge } from '../components/common/Badge';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { settingsService } from '../services/dashboardService';
import { authService } from '../services/authService';
import { formatDateTime } from '../utils/format';

type SettingsTab = 'account' | 'security' | 'migration' | 'system';

export const Settings: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const { addToast } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<SettingsTab>('account');

  const settingsQuery = useQuery({
    queryKey: ['app-settings'],
    queryFn: () => settingsService.get(),
  });

  const sessionsQuery = useQuery({
    queryKey: ['auth-sessions'],
    queryFn: () => authService.listSessions(),
  });

  // Account form state
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [email, setEmail] = useState(user?.email || '');
  const [savingProfile, setSavingProfile] = useState(false);

  // Password form state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [savingPassword, setSavingPassword] = useState(false);

  // Security & Migration defaults form state
  const [sessionTimeout, setSessionTimeout] = useState(30);
  const [loginMaxAttempts, setLoginMaxAttempts] = useState(10);
  const [retentionDays, setRetentionDays] = useState(7);
  const [defaultBatchSize, setDefaultBatchSize] = useState(1000);
  const [sqlChunkMb, setSqlChunkMb] = useState(16);
  const [defaultStrategy, setDefaultStrategy] = useState<'relational' | 'flatten' | 'json'>('relational');
  const [migTimeoutSec, setMigTimeoutSec] = useState(3600);
  const [savingConfig, setSavingConfig] = useState(false);

  useEffect(() => {
    const d = settingsQuery.data;
    if (!d) return;
    setFullName(d.account.full_name);
    setEmail(d.account.email);
    setSessionTimeout(d.security.session_timeout_minutes);
    setLoginMaxAttempts(d.security.login_max_attempts);
    setRetentionDays(d.security.export_retention_days);
    setDefaultBatchSize(d.migration.default_batch_size);
    setSqlChunkMb(d.migration.sql_chunk_size_mb);
    setDefaultStrategy(d.migration.default_mapping_strategy);
    setMigTimeoutSec(d.migration.migration_timeout_seconds);
  }, [settingsQuery.data]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await authService.updateProfile(fullName, email);
      await refreshUser();
      await queryClient.invalidateQueries({ queryKey: ['app-settings'] });
      addToast({ type: 'success', title: 'Profile updated' });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Update failed',
        message: err instanceof Error ? err.message : 'Unable to save profile.',
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPassword(true);
    try {
      const res = await authService.changePassword(currentPassword, newPassword);
      setCurrentPassword('');
      setNewPassword('');
      await queryClient.invalidateQueries({ queryKey: ['auth-sessions'] });
      addToast({ type: 'success', title: 'Password updated', message: res.message });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Password change failed',
        message: err instanceof Error ? err.message : 'Unable to change password.',
      });
    } finally {
      setSavingPassword(false);
    }
  };

  const handleRevokeSession = async (sessionId: string) => {
    try {
      await authService.revokeSession(sessionId);
      await queryClient.invalidateQueries({ queryKey: ['auth-sessions'] });
      addToast({ type: 'info', title: 'Session revoked' });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Failed to revoke session',
        message: err instanceof Error ? err.message : 'Error revoking session.',
      });
    }
  };

  const handleSaveAppSettings = async (payload: Record<string, unknown>) => {
    setSavingConfig(true);
    try {
      await settingsService.update(payload);
      await queryClient.invalidateQueries({ queryKey: ['app-settings'] });
      addToast({ type: 'success', title: 'Settings saved' });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Failed to save settings',
        message: err instanceof Error ? err.message : 'Error updating settings.',
      });
    } finally {
      setSavingConfig(false);
    }
  };

  const data = settingsQuery.data;

  return (
    <PageContainer>
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center">
          <SettingsIcon className="w-5 h-5" />
        </div>
        <div>
          <h1 className="text-2xl font-extrabold text-[#10264D]">Settings</h1>
          <p className="text-sm text-slate-500">
            Manage account security, default migration thresholds, audit logs, and infrastructure
            health.
          </p>
        </div>
      </div>

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-2">
        {(
          [
            { key: 'account', label: 'Account Settings', icon: UserIcon },
            { key: 'security', label: 'Security & Audit', icon: Shield },
            { key: 'migration', label: 'Migration Defaults', icon: Sliders },
            { key: 'system', label: 'System Health', icon: Server },
          ] as const
        ).map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              tab === key
                ? 'bg-[#1677F2] text-white shadow-sm'
                : 'bg-white text-[#10264D] border border-slate-200 hover:bg-[#EAF3FF]/50'
            }`}
          >
            <Icon className="w-4 h-4" />
            {label}
          </button>
        ))}
      </div>

      {settingsQuery.isLoading ? (
        <div className="bg-white rounded-2xl p-6 space-y-4">
          <LoadingSkeleton className="h-6 w-48" />
          <LoadingSkeleton className="h-24 w-full" />
        </div>
      ) : (
        <>
          {tab === 'account' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <form
                onSubmit={handleSaveProfile}
                className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4"
              >
                <h2 className="text-base font-extrabold text-[#10264D]">Administrator Profile</h2>
                <div>
                  <label htmlFor="profile-name" className="block text-xs font-bold text-[#10264D] mb-1">
                    Full Name
                  </label>
                  <input
                    id="profile-name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label htmlFor="profile-email" className="block text-xs font-bold text-[#10264D] mb-1">
                    Email Address
                  </label>
                  <input
                    id="profile-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
                <Button type="submit" isLoading={savingProfile} leftIcon={<Save className="w-4 h-4" />}>
                  Save Profile
                </Button>
              </form>

              <form
                onSubmit={handleChangePassword}
                className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4"
              >
                <div className="flex items-center gap-2">
                  <KeyRound className="w-4.5 h-4.5 text-[#1677F2]" />
                  <h2 className="text-base font-extrabold text-[#10264D]">Change Password</h2>
                </div>
                <div>
                  <label htmlFor="cur-pw" className="block text-xs font-bold text-[#10264D] mb-1">
                    Current Password
                  </label>
                  <input
                    id="cur-pw"
                    type="password"
                    required
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label htmlFor="new-pw" className="block text-xs font-bold text-[#10264D] mb-1">
                    New Password (min 8 characters)
                  </label>
                  <input
                    id="new-pw"
                    type="password"
                    required
                    minLength={8}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
                <Button type="submit" isLoading={savingPassword}>
                  Update Password
                </Button>
              </form>

              {/* Active Sessions */}
              <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
                <h2 className="text-base font-extrabold text-[#10264D]">Active Sessions</h2>
                {sessionsQuery.data && sessionsQuery.data.length > 0 ? (
                  <div className="divide-y divide-slate-100">
                    {sessionsQuery.data.map((s) => (
                      <div key={s.id} className="py-3 flex items-center justify-between gap-4 text-xs">
                        <div>
                          <div className="font-bold text-[#10264D]">
                            {s.ip_address || 'Local session'}
                          </div>
                          <div className="text-slate-500 truncate max-w-lg">
                            {s.user_agent || 'Web Client'} · Created {formatDateTime(s.created_at)}
                          </div>
                        </div>
                        <Button
                          size="sm"
                          variant="outline"
                          leftIcon={<Trash2 className="w-3.5 h-3.5" />}
                          onClick={() => handleRevokeSession(s.id)}
                        >
                          Revoke
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No active refresh sessions found.</p>
                )}
              </div>
            </div>
          )}

          {tab === 'security' && (
            <div className="space-y-6">
              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
                <h2 className="text-base font-extrabold text-[#10264D]">Security Policies</h2>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-xs font-bold text-[#10264D] mb-1">
                      Session Timeout (Minutes)
                    </label>
                    <input
                      type="number"
                      min={5}
                      max={1440}
                      value={sessionTimeout}
                      onChange={(e) => setSessionTimeout(Number(e.target.value))}
                      className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-[#10264D] mb-1">
                      Login Protection (Max Attempts)
                    </label>
                    <input
                      type="number"
                      min={3}
                      max={50}
                      value={loginMaxAttempts}
                      onChange={(e) => setLoginMaxAttempts(Number(e.target.value))}
                      className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-[#10264D] mb-1">
                      Export Retention Period (Days)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={90}
                      value={retentionDays}
                      onChange={(e) => setRetentionDays(Number(e.target.value))}
                      className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                    />
                  </div>
                </div>
                <div className="rounded-xl bg-[#EAF3FF] border border-blue-200 px-4 py-3 text-xs text-[#10264D]">
                  <strong>Credential Handling Policy:</strong> {data?.security.credential_handling}
                </div>
                <Button
                  isLoading={savingConfig}
                  leftIcon={<Save className="w-4 h-4" />}
                  onClick={() =>
                    handleSaveAppSettings({
                      session_timeout_minutes: sessionTimeout,
                      login_max_attempts: loginMaxAttempts,
                      export_retention_days: retentionDays,
                    })
                  }
                >
                  Save Security Settings
                </Button>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
                <h3 className="text-base font-extrabold text-[#10264D]">Recent Audit Log</h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="bg-[#F5F8FE] text-left font-bold text-slate-500">
                        <th className="py-2.5 px-3">Action</th>
                        <th className="py-2.5 px-3">Resource</th>
                        <th className="py-2.5 px-3">IP Address</th>
                        <th className="py-2.5 px-3">Timestamp</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(data?.recent_audit_logs || []).map((log) => (
                        <tr key={log.id}>
                          <td className="py-2.5 px-3 font-bold text-[#10264D]">{log.action}</td>
                          <td className="py-2.5 px-3 font-mono text-slate-600">
                            {log.resource_type}
                            {log.resource_id ? ` · ${log.resource_id}` : ''}
                          </td>
                          <td className="py-2.5 px-3 text-slate-500">{log.ip_address || '—'}</td>
                          <td className="py-2.5 px-3 text-slate-500">
                            {formatDateTime(log.created_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {tab === 'migration' && (
            <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
              <h2 className="text-base font-extrabold text-[#10264D]">Default Migration Settings</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-[#10264D] mb-1">
                    Default Batch Size (documents)
                  </label>
                  <input
                    type="number"
                    min={50}
                    max={50000}
                    value={defaultBatchSize}
                    onChange={(e) => setDefaultBatchSize(Number(e.target.value))}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#10264D] mb-1">
                    SQL File Splitting Threshold (MB)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={256}
                    value={sqlChunkMb}
                    onChange={(e) => setSqlChunkMb(Number(e.target.value))}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#10264D] mb-1">
                    Default Mapping Strategy
                  </label>
                  <select
                    value={defaultStrategy}
                    onChange={(e) =>
                      setDefaultStrategy(e.target.value as 'relational' | 'flatten' | 'json')
                    }
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white"
                  >
                    <option value="relational">Relational (Flatten + Child Tables)</option>
                    <option value="flatten">Flattened + JSON Arrays</option>
                    <option value="json">JSON Columns</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#10264D] mb-1">
                    Migration Timeout (Seconds)
                  </label>
                  <input
                    type="number"
                    min={60}
                    max={86400}
                    value={migTimeoutSec}
                    onChange={(e) => setMigTimeoutSec(Number(e.target.value))}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200"
                  />
                </div>
              </div>
              <Button
                isLoading={savingConfig}
                leftIcon={<Save className="w-4 h-4" />}
                onClick={() =>
                  handleSaveAppSettings({
                    default_batch_size: defaultBatchSize,
                    sql_chunk_size_mb: sqlChunkMb,
                    default_mapping_strategy: defaultStrategy,
                    migration_timeout_seconds: migTimeoutSec,
                  })
                }
              >
                Save Migration Defaults
              </Button>
            </div>
          )}

          {tab === 'system' && data?.system && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-extrabold text-[#10264D]">Application Database</span>
                  <Badge variant={data.system.database.status === 'healthy' ? 'success' : 'danger'}>
                    {data.system.database.status}
                  </Badge>
                </div>
                <p className="text-xs text-slate-500">
                  Dialect: <strong>{data.system.database.dialect || 'PostgreSQL'}</strong>
                </p>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-extrabold text-[#10264D]">Redis Broker</span>
                  <Badge
                    variant={
                      data.system.redis.status === 'healthy'
                        ? 'success'
                        : data.system.redis.status === 'degraded'
                        ? 'warning'
                        : 'danger'
                    }
                  >
                    {data.system.redis.status}
                  </Badge>
                </div>
                <p className="text-xs text-slate-500">
                  Mode: <strong>{data.system.redis.mode || 'redis'}</strong>
                  {data.system.redis.version ? ` · v${data.system.redis.version}` : ''}
                </p>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-extrabold text-[#10264D]">Background Worker</span>
                  <Badge variant={data.system.worker.status === 'healthy' ? 'success' : 'warning'}>
                    {data.system.worker.status}
                  </Badge>
                </div>
                <p className="text-xs text-slate-500">
                  Runner: <strong>{data.system.worker.mode}</strong>
                </p>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-extrabold text-[#10264D] flex items-center gap-2">
                    <Activity className="w-4 h-4 text-[#1677F2]" /> Export Storage & Version
                  </span>
                  <Badge variant="info">v{data.system.version}</Badge>
                </div>
                <p className="text-xs text-slate-500">
                  Free disk space: <strong>{data.system.storage.free_gb} GB</strong> of{' '}
                  {data.system.storage.total_gb} GB ({data.system.storage.used_percent}% used) ·
                  Env: <strong>{data.system.environment}</strong>
                </p>
              </div>
            </div>
          )}
        </>
      )}
    </PageContainer>
  );
};
