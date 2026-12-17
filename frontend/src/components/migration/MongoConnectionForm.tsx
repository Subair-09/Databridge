import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Eye,
  EyeOff,
  Info,
  Link2,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import { Button } from '../common/Button';
import type { TestConnectionResponse } from '../../types';

interface MongoConnectionFormProps {
  uri: string;
  onUriChange: (uri: string) => void;
  onTestConnection: () => Promise<void>;
  isTesting: boolean;
  connectionResult: TestConnectionResponse | null;
  connectionError: string | null;
}

export const MongoConnectionForm: React.FC<MongoConnectionFormProps> = ({
  uri,
  onUriChange,
  onTestConnection,
  isTesting,
  connectionResult,
  connectionError,
}) => {
  const [showUri, setShowUri] = useState(false);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      {/* Left: Source MongoDB Card */}
      <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-5">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
            <Database className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-extrabold text-[#10264D]">Source Database — MongoDB</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Enter your MongoDB Atlas or self-hosted connection URI. DataBridge connects strictly
              in read-only mode.
            </p>
          </div>
        </div>

        <div>
          <label htmlFor="mongo-uri" className="block text-xs font-bold text-[#10264D] mb-1.5">
            MongoDB Connection URI
          </label>
          <div className="relative">
            <Link2 className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              id="mongo-uri"
              type={showUri ? 'text' : 'password'}
              value={uri}
              onChange={(e) => onUriChange(e.target.value)}
              placeholder="mongodb+srv://username:password@cluster.mongodb.net/"
              autoComplete="off"
              spellCheck={false}
              className="w-full pl-10 pr-11 py-3 text-sm font-mono rounded-xl border border-slate-200 bg-[#F5F8FE]/60 text-[#10264D] placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25 focus:border-[#1677F2]"
            />
            <button
              type="button"
              onClick={() => setShowUri((prev) => !prev)}
              aria-label={showUri ? 'Hide MongoDB URI' : 'Show MongoDB URI'}
              className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
            >
              {showUri ? <EyeOff className="w-4.5 h-4.5" /> : <Eye className="w-4.5 h-4.5" />}
            </button>
          </div>
          <p className="text-[11px] text-slate-500 mt-1.5">
            Example: <code className="bg-slate-100 px-1.5 py-0.5 rounded">mongodb+srv://readonly_user:password@cluster0.mongodb.net/mydb</code>
          </p>
        </div>

        <div className="flex items-start gap-2.5 rounded-xl bg-[#EAF3FF] border border-blue-200/70 px-4 py-3 text-xs text-[#10264D]">
          <Info className="w-4 h-4 text-[#1677F2] shrink-0 mt-0.5" />
          <div>
            <strong>Security tip:</strong> Use a MongoDB user with{' '}
            <code className="font-semibold">read</code> or{' '}
            <code className="font-semibold">readAnyDatabase</code> permissions. Your URI is never
            logged, stored in plain text, or placed in browser URLs.
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button
            type="button"
            onClick={onTestConnection}
            isLoading={isTesting}
            disabled={!uri.trim()}
            leftIcon={<Zap className="w-4 h-4" />}
          >
            Test Connection
          </Button>

          {connectionResult?.connected && (
            <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-bold">
              <CheckCircle2 className="w-4 h-4" />
              Connection Successful ({connectionResult.database_count} DB
              {connectionResult.database_count === 1 ? '' : 's'})
            </div>
          )}
        </div>

        {connectionError && (
          <div
            role="alert"
            className="rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-red-700 space-y-1"
          >
            <div className="font-bold flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              Connection Failed
            </div>
            <p className="leading-relaxed">{connectionError}</p>
          </div>
        )}

        {connectionResult && (
          <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-4 space-y-2 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <div>
                <span className="text-slate-500 block">Host</span>
                <span className="font-bold text-[#10264D]">{connectionResult.masked_host}</span>
              </div>
              <div>
                <span className="text-slate-500 block">Server Version</span>
                <span className="font-bold text-[#10264D]">
                  {connectionResult.server_version || 'Detected'}
                </span>
              </div>
              <div>
                <span className="text-slate-500 block">Topology</span>
                <span className="font-bold text-[#10264D]">{connectionResult.deployment_type}</span>
              </div>
            </div>
            {connectionResult.warnings.length > 0 && (
              <div className="pt-2 border-t border-slate-200/80 space-y-1">
                {connectionResult.warnings.map((w, idx) => (
                  <p key={idx} className="text-amber-700 flex items-start gap-1.5">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                    <span>{w}</span>
                  </p>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right: Destination MySQL (cPanel Ready) Info Card */}
      <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 flex flex-col justify-between space-y-5">
        <div className="space-y-4">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center shrink-0 font-extrabold text-xs">
              SQL
            </div>
            <div>
              <h2 className="text-base font-extrabold text-[#10264D]">
                Destination — MySQL (cPanel Ready)
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Your export will be packaged for cPanel / phpMyAdmin import.
              </p>
            </div>
          </div>

          <div className="rounded-xl bg-[#EAF3FF]/80 border border-blue-200/70 p-4 text-xs text-[#10264D] leading-relaxed">
            <strong>No direct cPanel MySQL connection required.</strong> DataBridge generates a
            validated ZIP archive containing utf8mb4 MySQL SQL files that you import directly
            through phpMyAdmin.
          </div>

          <ul className="space-y-2.5 text-xs text-[#10264D]">
            {[
              'schema.sql with InnoDB tables, primary keys & indexes',
              'Chunked data_001.sql / data_002.sql respecting phpMyAdmin upload limits',
              'relationships.sql for confirmed foreign-key constraints',
              'migration-report.json with count & checksum verification',
              'Optional original_documents.json Extended JSON archive',
              'Step-by-step cPanel README.txt import instructions',
            ].map((item) => (
              <li key={item} className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#10B981] shrink-0 mt-0.5" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl bg-emerald-50 border border-emerald-200/80 p-3.5 flex items-center gap-2.5 text-xs text-emerald-800">
          <ShieldCheck className="w-5 h-5 text-[#10B981] shrink-0" />
          <span>
            <strong>Zero source modifications:</strong> DataBridge never runs write, update, delete,
            or drop commands on MongoDB.
          </span>
        </div>
      </div>
    </div>
  );
};
