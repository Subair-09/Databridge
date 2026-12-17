import React, { useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Database,
  FileArchive,
  HelpCircle,
  Mail,
  ShieldCheck,
} from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';

const FAQS = [
  {
    q: 'Does DataBridge modify or delete any data in my MongoDB database?',
    a: 'No. DataBridge enforces a strictly read-only PyMongo client using readPreference=secondaryPreferred. It never issues insert, update, delete, drop, or schema-altering commands against your MongoDB source.',
  },
  {
    q: 'Does DataBridge connect directly to my cPanel MySQL server?',
    a: 'No. By design, DataBridge never requires remote MySQL access to your cPanel host (which most shared hosting providers restrict). Instead, it generates a validated ZIP package containing utf8mb4 MySQL SQL files ready to import through cPanel phpMyAdmin.',
  },
  {
    q: 'How are nested MongoDB documents and arrays converted to MySQL?',
    a: 'In Relational mode, nested objects are flattened into snake_case columns (e.g. address.city → address_city), and arrays of objects are normalized into child tables with a foreign key referencing the parent primary key. You can also choose MySQL JSON storage for any column or collection.',
  },
  {
    q: 'What if my SQL export is larger than the phpMyAdmin upload limit?',
    a: 'DataBridge automatically splits large data exports into numbered SQL files (data_001.sql, data_002.sql, ...) based on your configured chunk threshold (default 16 MB). Import schema.sql first, then each data file in numerical order, and relationships.sql last.',
  },
  {
    q: 'Are my MongoDB credentials stored in DataBridge?',
    a: 'No. Raw MongoDB connection URIs are never written to PostgreSQL or application logs. During an active migration job, the URI is encrypted ephemerally with Fernet in memory/Redis and immediately purged once the migration completes, fails, or is cancelled.',
  },
];

const COMMON_ERRORS = [
  {
    title: 'AuthenticationFailed / User not authorized to listDatabases',
    fix: 'Ensure your MongoDB user has at least the read role on your target database. If using a single-database Atlas user, include the database name in your URI path: mongodb+srv://user:pass@cluster.mongodb.net/mydb.',
  },
  {
    title: 'ServerSelectionTimeoutError / IP Not Whitelisted',
    fix: 'On MongoDB Atlas, add your DataBridge server IP address under Network Access → IP Access List. For self-hosted MongoDB, verify firewall port 27017 allows inbound connections from DataBridge.',
  },
  {
    title: 'phpMyAdmin "Maximum execution time" or upload size limit exceeded',
    fix: 'Re-run the migration with a smaller SQL chunk size (e.g. 4 MB or 8 MB) or import the extracted SQL files using the MySQL CLI over cPanel SSH.',
  },
  {
    title: 'Migration status is "Completed with Errors"',
    fix: 'DataBridge never silently skips failed BSON conversions. Open the Migration Report to inspect failed_records, adjust the target column type (e.g., to TEXT or JSON), and re-run.',
  },
];

export const HelpSupport: React.FC = () => {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <PageContainer>
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center">
          <HelpCircle className="w-5 h-5" />
        </div>
        <div>
          <h1 className="text-2xl font-extrabold text-[#10264D]">Help & Documentation</h1>
          <p className="text-sm text-slate-500">
            Guides for connecting MongoDB safely, importing SQL ZIP packages into cPanel
            phpMyAdmin, and resolving migration errors.
          </p>
        </div>
      </div>

      {/* Read-Only Safety Callout */}
      <div className="rounded-2xl bg-emerald-50 border border-emerald-200/80 p-5 flex items-start gap-3.5 text-sm text-emerald-900">
        <ShieldCheck className="w-6 h-6 text-[#10B981] shrink-0 mt-0.5" />
        <div>
          <strong className="block font-extrabold">Your Source MongoDB Remains Completely Unchanged</strong>
          <p className="text-xs text-emerald-800/90 mt-1 leading-relaxed">
            DataBridge operates strictly in read-only extraction mode. We recommend creating a
            dedicated MongoDB user with <code className="font-semibold">read</code> privileges only.
          </p>
        </div>
      </div>

      {/* Two Core Guides */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <Database className="w-5 h-5 text-[#10B981]" />
            <h2 className="text-base font-extrabold text-[#10264D]">MongoDB Connection Guide</h2>
          </div>
          <ol className="text-xs text-slate-600 space-y-2.5 list-decimal list-inside leading-relaxed">
            <li>
              In <strong>MongoDB Atlas</strong> (or your self-hosted server), create a read-only
              database user with the <code className="bg-slate-100 px-1.5 py-0.5 rounded">read</code>{' '}
              or <code className="bg-slate-100 px-1.5 py-0.5 rounded">readAnyDatabase</code> role.
            </li>
            <li>Allowlist your DataBridge server IP address under Network Access.</li>
            <li>
              Copy your SRV or standard URI:
              <pre className="mt-1.5 p-2.5 rounded-xl bg-[#082B60] text-blue-100 font-mono text-[11px] overflow-x-auto">
                mongodb+srv://readonly_user:PASSWORD@cluster0.mongodb.net/mydb
              </pre>
            </li>
            <li>
              Paste the URI into <strong>New Migration → Step 1</strong> and click{' '}
              <strong>Test Connection</strong> to discover databases and collections.
            </li>
          </ol>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <FileArchive className="w-5 h-5 text-[#1677F2]" />
            <h2 className="text-base font-extrabold text-[#10264D]">
              cPanel phpMyAdmin MySQL Import Guide
            </h2>
          </div>
          <ol className="text-xs text-slate-600 space-y-2.5 list-decimal list-inside leading-relaxed">
            <li>Download your completed ZIP archive from the <strong>Download Centre</strong> and unzip it locally.</li>
            <li>In <strong>cPanel → MySQL Databases</strong>, create a new database and MySQL user, then assign <strong>ALL PRIVILEGES</strong>.</li>
            <li>Open <strong>phpMyAdmin</strong> from cPanel and select your new database in the left sidebar.</li>
            <li>Open the <strong>Import</strong> tab and import <code className="bg-slate-100 px-1.5 py-0.5 rounded">schema.sql</code> first.</li>
            <li>Import <code className="bg-slate-100 px-1.5 py-0.5 rounded">data.sql</code> (or <code className="bg-slate-100 px-1.5 py-0.5 rounded">data_001.sql</code>, <code className="bg-slate-100 px-1.5 py-0.5 rounded">data_002.sql</code>... in numerical order).</li>
            <li>If present, import <code className="bg-slate-100 px-1.5 py-0.5 rounded">relationships.sql</code> last to enforce foreign-key constraints.</li>
          </ol>
        </div>
      </div>

      {/* Common Migration Errors */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-4">
        <div className="flex items-center gap-2.5">
          <AlertTriangle className="w-5 h-5 text-[#F59E0B]" />
          <h2 className="text-base font-extrabold text-[#10264D]">Common Migration Errors & Fixes</h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {COMMON_ERRORS.map((err) => (
            <div key={err.title} className="rounded-xl bg-[#F5F8FE] border border-slate-200/70 p-4">
              <div className="text-xs font-extrabold text-[#10264D]">{err.title}</div>
              <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{err.fix}</p>
            </div>
          ))}
        </div>
      </div>

      {/* FAQ Accordion */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-6 space-y-3">
        <div className="flex items-center gap-2.5 mb-2">
          <BookOpen className="w-5 h-5 text-[#1677F2]" />
          <h2 className="text-base font-extrabold text-[#10264D]">Frequently Asked Questions</h2>
        </div>
        <div className="divide-y divide-slate-100">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div key={item.q} className="py-3">
                <button
                  type="button"
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="w-full flex items-center justify-between gap-4 text-left text-sm font-bold text-[#10264D]"
                >
                  <span>{item.q}</span>
                  {isOpen ? (
                    <ChevronUp className="w-4 h-4 text-slate-400 shrink-0" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-slate-400 shrink-0" />
                  )}
                </button>
                {isOpen && (
                  <p className="mt-2 text-xs text-slate-600 leading-relaxed">{item.a}</p>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Contact Support */}
      <div className="rounded-2xl bg-gradient-to-r from-[#082B60] to-[#1677F2] text-white p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-xl bg-white/15 flex items-center justify-center shrink-0">
            <Mail className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-extrabold">Need Migration Engineering Assistance?</h3>
            <p className="text-xs text-blue-100 mt-0.5">
              Include your Migration ID and migration-report.json when contacting your platform
              operations team.
            </p>
          </div>
        </div>
        <a
          href="mailto:support@databridge.local?subject=DataBridge%20Migration%20Support"
          className="inline-flex items-center justify-center px-5 py-2.5 rounded-xl bg-white text-[#082B60] font-bold text-xs hover:bg-blue-50 transition-colors shrink-0"
        >
          Contact Support
        </a>
      </div>
    </PageContainer>
  );
};
