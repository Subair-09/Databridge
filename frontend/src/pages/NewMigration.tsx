import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Play, ShieldCheck } from 'lucide-react';
import { PageContainer } from '../components/layout/PageContainer';
import { MigrationStepper } from '../components/migration/MigrationStepper';
import { MongoConnectionForm } from '../components/migration/MongoConnectionForm';
import { DatabaseSelector } from '../components/migration/DatabaseSelector';
import { MigrationConfiguration } from '../components/migration/MigrationConfiguration';
import { SchemaMapping } from '../components/migration/SchemaMapping';
import { MigrationSummary } from '../components/migration/MigrationSummary';
import { Button } from '../components/common/Button';
import { Modal } from '../components/common/Modal';
import { useToast } from '../contexts/ToastContext';
import { mongodbService } from '../services/mongodbService';
import { migrationService } from '../services/migrationService';
import type {
  CollectionSelectionItem,
  InspectSchemaResponse,
  MigrationConfigInput,
  RelationshipMapping,
  TableMapping,
  TestConnectionResponse,
} from '../types';

const DEFAULT_CONFIG: MigrationConfigInput = {
  batch_size: 1000,
  mapping_strategy: 'relational',
  nested_object_strategy: 'flatten',
  full_scan: true,
  preserve_object_ids: true,
  convert_nested_documents: true,
  handle_arrays: 'child_table',
  create_primary_keys: true,
  create_relationships: true,
  null_handling: 'preserve_null',
  date_conversion: 'utc_datetime3',
  sql_chunk_size_mb: 4,
  sql_chunk_rows: 10000,
  compress_sql_files: true,
  include_original_json: true,
  include_checksums: true,
};

export const NewMigration: React.FC = () => {
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [step, setStep] = useState(1);
  const [maxReachedStep, setMaxReachedStep] = useState(1);

  // Step 1 state (kept strictly in React state, NEVER logged or added to URL)
  const [uri, setUri] = useState('');
  const [isTesting, setIsTesting] = useState(false);
  const [connectionResult, setConnectionResult] = useState<TestConnectionResponse | null>(null);
  const [connectionError, setConnectionError] = useState<string | null>(null);

  // Step 2 state
  const [selectedCollections, setSelectedCollections] = useState<CollectionSelectionItem[]>([]);

  // Step 3 state
  const [config, setConfig] = useState<MigrationConfigInput>(DEFAULT_CONFIG);
  const [isInspecting, setIsInspecting] = useState(false);
  const [schemaMeta, setSchemaMeta] = useState<InspectSchemaResponse | null>(null);
  const [tables, setTables] = useState<TableMapping[]>([]);
  const [relationships, setRelationships] = useState<RelationshipMapping[]>([]);

  // Step 4 state
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [isStarting, setIsStarting] = useState(false);

  const handleTestConnection = async () => {
    setIsTesting(true);
    setConnectionError(null);
    setConnectionResult(null);
    try {
      const res = await mongodbService.testConnection(uri.trim());
      setConnectionResult(res);
      // Pre-select all discovered collections from the URI's target DB (or all DBs if none specified)
      // so zero collections are accidentally left behind; admin still reviews & confirms in Step 2.
      const pathMatch = uri.trim().match(/^mongodb(?:\+srv)?:\/\/[^/]+\/([^?/#]+)/i);
      const uriDbName = pathMatch?.[1];
      const targetDbs =
        uriDbName && res.databases.some((d) => d.name === uriDbName)
          ? res.databases.filter((d) => d.name === uriDbName)
          : res.databases;
      const preselected: CollectionSelectionItem[] = targetDbs.flatMap((db) =>
        db.collections.map((c) => ({
          database_name: db.name,
          collection_name: c.collection_name,
        }))
      );
      setSelectedCollections(preselected);
      addToast({
        type: 'success',
        title: 'MongoDB Connected',
        message: `${res.message} Pre-selected ${preselected.length} collection(s) for review.`,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to connect to MongoDB.';
      setConnectionError(msg);
    } finally {
      setIsTesting(false);
    }
  };

  const runSchemaInspection = async (nextConfig = config) => {
    if (selectedCollections.length === 0) return;
    setIsInspecting(true);
    try {
      const res = await mongodbService.inspectSchema({
        uri: uri.trim(),
        collections: selectedCollections,
        full_scan: Boolean(nextConfig.full_scan),
        mapping_strategy: nextConfig.mapping_strategy,
        nested_object_strategy: nextConfig.nested_object_strategy || 'flatten',
        preserve_object_ids: nextConfig.preserve_object_ids,
        convert_nested_documents: nextConfig.convert_nested_documents,
        handle_arrays: nextConfig.handle_arrays,
        create_primary_keys: nextConfig.create_primary_keys,
        create_relationships: nextConfig.create_relationships,
      });
      setSchemaMeta(res);
      setTables(res.tables);
      setRelationships(res.relationships);
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Schema inspection failed',
        message: err instanceof Error ? err.message : 'Could not inspect selected collections.',
      });
    } finally {
      setIsInspecting(false);
    }
  };

  const goNext = async () => {
    if (step === 1) {
      if (!connectionResult?.connected) {
        addToast({
          type: 'warning',
          title: 'Test your connection first',
          message: 'Verify read-only connectivity to MongoDB before selecting collections.',
        });
        return;
      }
      setStep(2);
      setMaxReachedStep((m) => Math.max(m, 2));
      return;
    }

    if (step === 2) {
      if (selectedCollections.length === 0) {
        addToast({
          type: 'warning',
          title: 'Select at least one collection',
          message: 'Choose one or more MongoDB collections to migrate.',
        });
        return;
      }
      setStep(3);
      setMaxReachedStep((m) => Math.max(m, 3));
      await runSchemaInspection();
      return;
    }

    if (step === 3) {
      setStep(4);
      setMaxReachedStep((m) => Math.max(m, 4));
    }
  };

  const handleStartMigration = async () => {
    setIsStarting(true);
    try {
      const created = await migrationService.create({
        uri: uri.trim(),
        collections: selectedCollections,
        configuration: {
          ...config,
          tables,
          relationships,
        },
        start_immediately: true,
      });
      setConfirmOpen(false);
      // Clear URI from component memory immediately upon dispatch
      setUri('');
      addToast({
        type: 'success',
        title: 'Migration Started',
        message: `Tracking live progress for ${created.migration_id}`,
      });
      navigate(`/migrations/${created.migration_id}/monitor`);
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Failed to start migration',
        message: err instanceof Error ? err.message : 'Unable to launch migration job.',
      });
    } finally {
      setIsStarting(false);
    }
  };

  return (
    <PageContainer>
      {/* Hero Banner matching DataBridge Design */}
      <div className="rounded-2xl bg-gradient-to-r from-[#082B60] via-[#0F459E] to-[#1677F2] text-white px-6 py-5 shadow-lg flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">New Migration</h1>
          <p className="text-sm text-blue-100/90 mt-0.5">
            Extract MongoDB collections, transform BSON into MySQL schemas, and package for cPanel
            phpMyAdmin.
          </p>
        </div>
        <div className="inline-flex items-center gap-2.5 bg-white text-[#10264D] px-4 py-2.5 rounded-2xl shadow-sm self-start sm:self-auto">
          <ShieldCheck className="w-5 h-5 text-[#10B981] shrink-0" />
          <div className="leading-tight">
            <div className="text-xs font-extrabold">Read-Only Access</div>
            <div className="text-[11px] text-slate-500">Your MongoDB data remains safe</div>
          </div>
        </div>
      </div>

      <MigrationStepper
        currentStep={step}
        maxReachedStep={maxReachedStep}
        onStepClick={(s) => setStep(s)}
      />

      {/* Step Content */}
      {step === 1 && (
        <MongoConnectionForm
          uri={uri}
          onUriChange={(next) => {
            setUri(next);
            if (connectionResult) setConnectionResult(null);
            if (connectionError) setConnectionError(null);
          }}
          onTestConnection={handleTestConnection}
          isTesting={isTesting}
          connectionResult={connectionResult}
          connectionError={connectionError}
        />
      )}

      {step === 2 && connectionResult && (
        <DatabaseSelector
          databases={connectionResult.databases}
          selected={selectedCollections}
          onChange={setSelectedCollections}
        />
      )}

      {step === 3 && (
        <div className="space-y-6">
          <MigrationConfiguration
            config={config}
            onChange={setConfig}
            onReinspectSchema={() => runSchemaInspection(config)}
            isInspecting={isInspecting}
          />
          {isInspecting ? (
            <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card p-10 text-center text-sm text-slate-500">
              Inspecting MongoDB documents and inferring MySQL column types...
            </div>
          ) : (
            <SchemaMapping
              tables={tables}
              relationships={relationships}
              warnings={schemaMeta?.warnings || []}
              consistencyNotice={schemaMeta?.consistency_notice}
              onTablesChange={setTables}
              onRelationshipsChange={setRelationships}
            />
          )}
        </div>
      )}

      {step === 4 && connectionResult && (
        <MigrationSummary
          maskedHost={connectionResult.masked_host}
          databases={connectionResult.databases}
          selectedCollections={selectedCollections}
          tables={tables}
          relationships={relationships}
          config={config}
        />
      )}

      {/* Footer Action Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-card px-6 py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 text-xs text-slate-600">
          <ShieldCheck className="w-4.5 h-4.5 text-[#10B981] shrink-0" />
          <span>DataBridge only reads from MongoDB. No source records will be modified or deleted.</span>
        </div>

        <div className="flex items-center gap-3">
          {step > 1 && (
            <Button
              variant="outline"
              leftIcon={<ArrowLeft className="w-4 h-4" />}
              onClick={() => setStep((s) => Math.max(1, s - 1))}
            >
              Back
            </Button>
          )}
          {step < 4 ? (
            <Button
              rightIcon={<ArrowRight className="w-4 h-4" />}
              onClick={goNext}
              disabled={
                (step === 1 && !connectionResult?.connected) ||
                (step === 2 && selectedCollections.length === 0) ||
                isInspecting
              }
            >
              Continue
            </Button>
          ) : (
            <Button
              leftIcon={<Play className="w-4 h-4" />}
              onClick={() => setConfirmOpen(true)}
            >
              Start Migration
            </Button>
          )}
        </div>
      </div>

      {/* Confirmation Dialog before starting migration */}
      <Modal
        open={confirmOpen}
        onClose={() => !isStarting && setConfirmOpen(false)}
        title="Confirm Migration Start"
        subtitle="Review your selection before starting read-only MongoDB extraction."
        footer={
          <>
            <Button
              variant="outline"
              disabled={isStarting}
              onClick={() => setConfirmOpen(false)}
            >
              Cancel
            </Button>
            <Button
              isLoading={isStarting}
              leftIcon={<Play className="w-4 h-4" />}
              onClick={handleStartMigration}
            >
              Confirm & Start Migration
            </Button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-slate-600">
          <p>
            DataBridge will extract <strong>{selectedCollections.length}</strong> collection(s) from{' '}
            <strong className="text-[#10264D]">{connectionResult?.masked_host}</strong> into{' '}
            <strong>{tables.length}</strong> MySQL table(s) and package the SQL files into a
            downloadable ZIP archive.
          </p>
          <div className="rounded-xl bg-[#EAF3FF] border border-blue-200 px-4 py-3 text-xs text-[#10264D]">
            Your MongoDB URI is encrypted ephemerally for this job and automatically purged as soon
            as the migration completes or fails.
          </div>
        </div>
      </Modal>
    </PageContainer>
  );
};
