from __future__ import annotations

import logging
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.logging import redact_sensitive_text
from app.core.redis_client import progress_broker
from app.core.security import decrypt_ephemeral_uri
from app.export.packager import create_export_zip
from app.models.export_package import ExportPackage
from app.models.migration import Migration, MigrationCollection, MigrationConfiguration
from app.models.report import MigrationReport
from app.mongodb.client import open_readonly_mongo
from app.mongodb.extractor import MongoBatchExtractor, serialize_checkpoint_id
from app.schemas.mongodb import RelationshipMappingSchema, TableMappingSchema
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification
from app.sql_generator.generator import (
    ChunkedSqlDataWriter,
    generate_relationships_sql,
    generate_schema_sql,
)
from app.transformation.schema_mapper import (
    build_schema_from_samples,
    merge_full_scan_into_tables,
    sanitize_mysql_identifier,
)
from app.transformation.transformer import DocumentTransformer
from app.validation.validator import validate_migration_export

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _publish_state(
    db: Session,
    migration: Migration,
    *,
    status: Optional[str] = None,
    stage: Optional[str] = None,
    current_collection: Optional[str] = None,
    progress_percent: Optional[float] = None,
    batch: Optional[int] = None,
    started_monotonic: Optional[float] = None,
    export_id: Optional[str] = None,
) -> None:
    if status is not None:
        migration.status = status
    if stage is not None:
        migration.current_stage = stage
    if current_collection is not None:
        migration.current_collection = current_collection
    if progress_percent is not None:
        migration.progress_percent = round(min(100.0, max(0.0, progress_percent)), 2)
    if batch is not None:
        migration.current_batch = batch
    db.commit()

    elapsed = 0.0
    if started_monotonic is not None:
        elapsed = round(max(0.0, time.monotonic() - started_monotonic), 2)
    elif migration.started_at:
        sa = migration.started_at
        if sa.tzinfo is None:
            sa = sa.replace(tzinfo=timezone.utc)
        elapsed = round(max(0.0, (_utcnow() - sa).total_seconds()), 2)

    eta: Optional[float] = None
    if (
        migration.status in ("running", "validating")
        and migration.total_documents > 0
        and migration.extracted_documents > 0
        and elapsed > 0.5
        and migration.extracted_documents < migration.total_documents
    ):
        rate = migration.extracted_documents / elapsed
        if rate > 0:
            eta = round((migration.total_documents - migration.extracted_documents) / rate, 1)

    payload = {
        "migration_id": migration.migration_id,
        "source_name": migration.source_name,
        "status": migration.status,
        "current_stage": migration.current_stage,
        "current_collection": migration.current_collection,
        "documents_processed": migration.extracted_documents,
        "total_estimated_documents": migration.total_documents,
        "successful_records": migration.exported_documents,
        "failed_records": migration.failed_documents,
        "skipped_records": migration.skipped_documents,
        "progress_percent": migration.progress_percent,
        "current_batch": migration.current_batch,
        "elapsed_seconds": elapsed,
        "estimated_remaining_seconds": eta,
        "error_summary": migration.error_summary,
        "export_id": export_id,
        "updated_at": _utcnow().isoformat(),
    }
    progress_broker.publish_progress(migration.migration_id, payload)


def _get_retention_days(db: Session) -> int:
    from app.models.admin_user import AppSetting

    settings = get_settings()
    row = db.execute(select(AppSetting).where(AppSetting.key == "export_retention_days")).scalar_one_or_none()
    if row and isinstance(row.value_json, dict) and "value" in row.value_json:
        try:
            return max(1, int(row.value_json["value"]))
        except Exception:
            pass
    return settings.default_export_retention_days


def execute_migration_pipeline(
    migration_pk: str,
    *,
    resume_from_checkpoint: bool = False,
    db_session_factory=None,
) -> dict[str, Any]:
    """Execute the full MongoDB -> MySQL SQL -> ZIP migration pipeline safely with checkpointing."""
    settings = get_settings()
    db: Session = (db_session_factory or SessionLocal)()
    migration: Optional[Migration] = None
    work_dir: Optional[Path] = None
    lock_acquired = False
    started_monotonic = time.monotonic()

    try:
        migration = db.get(Migration, migration_pk)
        if migration is None:
            raise ValueError(f"Migration record '{migration_pk}' not found.")

        migration_code = migration.migration_id
        lock_acquired = progress_broker.acquire_migration_lock(
            migration_code, ttl_seconds=settings.default_migration_timeout_seconds
        )
        if not lock_acquired:
            raise RuntimeError(f"Migration '{migration_code}' is already running on another worker.")

        encrypted_uri = progress_broker.get_ephemeral_secret(migration_code)
        if not encrypted_uri:
            raise RuntimeError(
                "Ephemeral MongoDB connection credentials are missing or expired. "
                "Retry the migration and supply the MongoDB URI again."
            )

        uri = decrypt_ephemeral_uri(encrypted_uri)
        config: Optional[MigrationConfiguration] = migration.configuration
        collections: list[MigrationCollection] = list(migration.collections)
        if not collections:
            raise RuntimeError("No MongoDB collections selected for this migration.")

        # Reset counters unless resuming from checkpoint
        if not resume_from_checkpoint:
            migration.extracted_documents = 0
            migration.transformed_documents = 0
            migration.exported_documents = 0
            migration.failed_documents = 0
            migration.skipped_documents = 0
            migration.current_batch = 0
            migration.error_summary = None
            migration.completed_at = None
            for col_rec in collections:
                col_rec.processed_count = 0
                col_rec.exported_count = 0
                col_rec.failed_count = 0
                col_rec.last_processed_id = None
                col_rec.status = "pending"

        migration.started_at = migration.started_at or _utcnow()
        progress_broker.clear_cancel_flag(migration_code)

        work_dir = settings.temp_dir_path / f"work_{migration_code}"
        if not resume_from_checkpoint and work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)
        work_dir.mkdir(parents=True, exist_ok=True)
        sql_dir = work_dir / "sql"
        sql_dir.mkdir(parents=True, exist_ok=True)

        # STAGE 1: Connecting to MongoDB
        _publish_state(
            db,
            migration,
            status="connecting",
            stage="Connecting to MongoDB",
            progress_percent=3.0,
            started_monotonic=started_monotonic,
        )

        failed_records_all: list[dict[str, Any]] = []
        skipped_records_all: list[dict[str, Any]] = []
        warnings_all: list[str] = []
        per_collection_report: list[dict[str, Any]] = []

        with open_readonly_mongo(uri) as client:
            client.ping()
            meta = client.get_server_metadata()
            if not meta.get("snapshot_supported"):
                warnings_all.append(
                    "Source MongoDB deployment does not report replica-set snapshot support; "
                    "concurrent source writes during extraction may affect point-in-time consistency."
                )

            if progress_broker.is_cancelled(migration_code):
                raise InterruptedError("Migration cancelled by user.")

            # STAGE 2: Inspecting collections
            _publish_state(
                db,
                migration,
                status="running",
                stage="Inspecting collections",
                progress_percent=8.0,
                started_monotonic=started_monotonic,
            )

            batch_size = config.batch_size if config else settings.default_batch_size
            extractor = MongoBatchExtractor(client, batch_size=batch_size)

            total_estimated = 0
            samples_for_schema: list[dict[str, Any]] = []
            for col_rec in collections:
                cnt = extractor.count_collection(col_rec.database_name, col_rec.collection_name)
                col_rec.document_count = cnt
                total_estimated += cnt

            migration.total_documents = total_estimated
            db.commit()

            # Always perform a streaming full-collection schema discovery pass across ALL documents
            # so ZERO fields, nested arrays, or wide strings are ever missed, then merge with any user edits.
            for col_rec in collections:
                coll = client.get_database(col_rec.database_name)[col_rec.collection_name]

                def _stream_all(c=coll):
                    cur = c.find({}).batch_size(1000)
                    try:
                        for d in cur:
                            yield d
                    finally:
                        try:
                            cur.close()
                        except Exception:
                            pass

                samples_for_schema.append(
                    {
                        "database_name": col_rec.database_name,
                        "collection_name": col_rec.collection_name,
                        "document_count": col_rec.document_count,
                        "documents": _stream_all(),
                    }
                )

            discovered_tables, discovered_rels, schema_warns = build_schema_from_samples(
                samples_for_schema,
                mapping_strategy=config.mapping_strategy if config else "relational",
                preserve_object_ids=config.preserve_object_ids if config else True,
                convert_nested_documents=config.convert_nested_documents if config else True,
                handle_arrays=config.handle_arrays if config else "child_table",
                create_primary_keys=config.create_primary_keys if config else True,
                create_relationships=config.create_relationships if config else True,
                date_conversion=config.date_conversion if config else "utc_datetime3",
            )
            warnings_all.extend(schema_warns)

            saved_schema = config.schema_mapping_json if config else None
            if saved_schema and saved_schema.get("tables"):
                approved_tables = [TableMappingSchema.model_validate(t) for t in saved_schema["tables"]]
                approved_rels = [
                    RelationshipMappingSchema.model_validate(r)
                    for r in saved_schema.get("relationships", [])
                ]
                tables, relationships = merge_full_scan_into_tables(
                    approved_tables,
                    approved_rels,
                    discovered_tables,
                    discovered_rels,
                )
            else:
                tables = discovered_tables
                relationships = discovered_rels

            # Update target table names on collection records
            parent_table_lookup = {
                (t.source_database, t.source_collection): t.table_name
                for t in tables
                if not t.is_child_table
            }
            for col_rec in collections:
                col_rec.target_table_name = parent_table_lookup.get(
                    (col_rec.database_name, col_rec.collection_name),
                    col_rec.target_table_name,
                )
            db.commit()

            # STAGE 3: Generating MySQL schema
            _publish_state(
                db,
                migration,
                stage="Generating MySQL schema",
                progress_percent=14.0,
                started_monotonic=started_monotonic,
            )
            schema_file = generate_schema_sql(
                sql_dir,
                tables,
                migration_id=migration_code,
                source_name=migration.source_name,
            )
            relationships_file = generate_relationships_sql(
                sql_dir,
                relationships,
                tables,
                migration_id=migration_code,
            )

            # STAGE 4: Extracting, transforming, and streaming SQL data files
            include_orig = config.include_original_json if config else True
            orig_json_path: Optional[Path] = work_dir / "original_documents.json" if include_orig else None
            orig_fh = orig_json_path.open("a" if resume_from_checkpoint else "w", encoding="utf-8") if orig_json_path else None

            transformer = DocumentTransformer(
                tables,
                null_handling=config.null_handling if config else "preserve_null",
                date_conversion=config.date_conversion if config else "utc_datetime3",
                include_original_json=include_orig,
            )
            sql_writer = ChunkedSqlDataWriter(
                sql_dir,
                tables,
                migration_id=migration_code,
                max_chunk_bytes=(config.sql_chunk_size_mb if config else 16) * 1024 * 1024,
                max_chunk_rows=config.sql_chunk_rows if config else 10000,
            )

            parent_table_names = {t.table_name for t in tables if not t.is_child_table}
            exported_parent_rows_total = 0
            total_batches_run = migration.current_batch

            try:
                for col_rec in collections:
                    if progress_broker.is_cancelled(migration_code):
                        raise InterruptedError("Migration cancelled by user.")

                    if resume_from_checkpoint and col_rec.status == "completed":
                        per_collection_report.append(
                            {
                                "database_name": col_rec.database_name,
                                "collection_name": col_rec.collection_name,
                                "target_table_name": col_rec.target_table_name,
                                "original_document_count": col_rec.document_count,
                                "extracted_count": col_rec.processed_count,
                                "exported_count": col_rec.exported_count,
                                "failed_count": col_rec.failed_count,
                                "resumed_completed": True,
                            }
                        )
                        continue

                    col_rec.status = "running"
                    coll_label = f"{col_rec.database_name}.{col_rec.collection_name}"
                    _publish_state(
                        db,
                        migration,
                        stage="Extracting documents",
                        current_collection=coll_label,
                        started_monotonic=started_monotonic,
                    )

                    resume_cursor = col_rec.last_processed_id if resume_from_checkpoint else None
                    col_extracted = col_rec.processed_count if resume_from_checkpoint else 0
                    col_exported = col_rec.exported_count if resume_from_checkpoint else 0
                    col_failed = col_rec.failed_count if resume_from_checkpoint else 0

                    for batch_res in extractor.extract_batches(
                        col_rec.database_name,
                        col_rec.collection_name,
                        resume_after_id=resume_cursor,
                        should_cancel=lambda: progress_broker.is_cancelled(migration_code),
                    ):
                        if progress_broker.is_cancelled(migration_code):
                            raise InterruptedError("Migration cancelled by user.")

                        total_batches_run += 1
                        batch_len = len(batch_res.documents)

                        _publish_state(
                            db,
                            migration,
                            stage="Transforming BSON data",
                            current_collection=coll_label,
                            batch=total_batches_run,
                            started_monotonic=started_monotonic,
                        )
                        tx = transformer.transform_batch(
                            col_rec.database_name,
                            col_rec.collection_name,
                            batch_res.documents,
                        )

                        if orig_fh and tx.original_json_lines:
                            for line in tx.original_json_lines:
                                orig_fh.write(line + "\n")

                        _publish_state(
                            db,
                            migration,
                            stage="Generating SQL data files",
                            current_collection=coll_label,
                            batch=total_batches_run,
                            started_monotonic=started_monotonic,
                        )

                        # Write parent tables first, then child tables
                        batch_parent_written = 0
                        ordered_table_names = [
                            tn for tn in tx.table_rows if tn in parent_table_names
                        ] + [
                            tn for tn in tx.table_rows if tn not in parent_table_names
                        ]
                        for tn in ordered_table_names:
                            written = sql_writer.write_table_rows(tn, tx.table_rows[tn])
                            if tn in parent_table_names:
                                batch_parent_written += written

                        col_extracted += batch_len
                        col_exported += batch_parent_written
                        col_failed += len(tx.failed_records)
                        exported_parent_rows_total += batch_parent_written

                        migration.extracted_documents += batch_len
                        migration.transformed_documents += tx.transformed_docs
                        migration.exported_documents += batch_parent_written
                        migration.failed_documents += len(tx.failed_records)
                        migration.skipped_documents += len(tx.skipped_records)

                        for fr in tx.failed_records:
                            if len(failed_records_all) < 500:
                                failed_records_all.append(
                                    {
                                        "database": fr.database_name,
                                        "collection": fr.collection_name,
                                        "document_id": fr.document_id,
                                        "table_name": fr.table_name,
                                        "reason": fr.reason,
                                    }
                                )
                        for sr in tx.skipped_records:
                            if len(skipped_records_all) < 500:
                                skipped_records_all.append(
                                    {
                                        "database": sr.database_name,
                                        "collection": sr.collection_name,
                                        "document_id": sr.document_id,
                                        "table_name": sr.table_name,
                                        "reason": sr.reason,
                                    }
                                )
                        if tx.warnings:
                            for w in tx.warnings:
                                if w not in warnings_all and len(warnings_all) < 200:
                                    warnings_all.append(w)

                        # Persist checkpoint after every batch for worker failure recovery
                        col_rec.processed_count = col_extracted
                        col_rec.exported_count = col_exported
                        col_rec.failed_count = col_failed
                        if batch_res.last_id is not None:
                            col_rec.last_processed_id = serialize_checkpoint_id(batch_res.last_id)

                        migration.checkpoint_data = {
                            "last_collection": coll_label,
                            "last_batch": total_batches_run,
                            "updated_at": _utcnow().isoformat(),
                        }

                        pct = (
                            15.0 + 67.0 * (migration.extracted_documents / max(1, migration.total_documents))
                            if migration.total_documents > 0
                            else 80.0
                        )
                        _publish_state(
                            db,
                            migration,
                            stage="Extracting documents",
                            current_collection=coll_label,
                            progress_percent=min(82.0, pct),
                            batch=total_batches_run,
                            started_monotonic=started_monotonic,
                        )

                    col_rec.status = "completed_with_errors" if col_failed > 0 else "completed"
                    db.commit()
                    per_collection_report.append(
                        {
                            "database_name": col_rec.database_name,
                            "collection_name": col_rec.collection_name,
                            "target_table_name": col_rec.target_table_name,
                            "original_document_count": col_rec.document_count,
                            "extracted_count": col_extracted,
                            "exported_count": col_exported,
                            "failed_count": col_failed,
                        }
                    )
            finally:
                if orig_fh:
                    orig_fh.close()

            data_files = sql_writer.finalize()

        if progress_broker.is_cancelled(migration_code):
            raise InterruptedError("Migration cancelled by user.")

        # STAGE 5: Validating exported records (pre-ZIP)
        _publish_state(
            db,
            migration,
            status="validating",
            stage="Validating exported records",
            current_collection=None,
            progress_percent=86.0,
            started_monotonic=started_monotonic,
        )

        include_checksums = config.include_checksums if config else True
        pre_validation = validate_migration_export(
            tables=tables,
            relationships=relationships,
            source_document_count=migration.total_documents,
            extracted_document_count=migration.extracted_documents,
            transformed_document_count=migration.transformed_documents,
            exported_parent_rows=exported_parent_rows_total,
            failed_records=failed_records_all,
            skipped_records=skipped_records_all,
            schema_file=schema_file,
            data_files=data_files,
            relationships_file=relationships_file,
            zip_path=None,
            include_checksums=include_checksums,
        )

        duration_seconds = round(max(0.01, time.monotonic() - started_monotonic), 2)
        generated_sql_names = [schema_file.name, *[f.name for f in data_files]]
        if relationships_file:
            generated_sql_names.append(relationships_file.name)

        report_payload: dict[str, Any] = {
            "migration_id": migration_code,
            "source_database": migration.source_name,
            "masked_source_host": migration.masked_source_host,
            "selected_collections": per_collection_report,
            "counts": {
                "original_documents": migration.total_documents,
                "extracted_documents": migration.extracted_documents,
                "transformed_documents": migration.transformed_documents,
                "exported_parent_records": exported_parent_rows_total,
                "exported_total_sql_rows": sql_writer.total_rows_written,
                "failed_records": migration.failed_documents,
                "skipped_records": migration.skipped_documents,
            },
            "table_row_counts": sql_writer.table_row_counts,
            "generated_tables": [t.table_name for t in tables],
            "generated_sql_files": generated_sql_names,
            "failed_records": failed_records_all,
            "skipped_records": skipped_records_all,
            "duration_seconds": duration_seconds,
            "validation": pre_validation,
            "warnings": list(dict.fromkeys([*warnings_all, *pre_validation.get("warnings", [])])),
            "errors": pre_validation.get("errors", []),
            "generated_at": _utcnow().isoformat(),
        }

        # STAGE 6: Creating ZIP package
        _publish_state(
            db,
            migration,
            status="validating",
            stage="Creating ZIP package",
            progress_percent=92.0,
            started_monotonic=started_monotonic,
        )

        safe_src = sanitize_mysql_identifier(migration.source_name, prefix_if_digit="db_")[:32]
        zip_filename = f"DataBridge_{safe_src}_{migration_code}.zip"
        zip_output_path = settings.export_dir_path / zip_filename

        compress_sql = config.compress_sql_files if config else True
        packaged = create_export_zip(
            output_zip_path=zip_output_path,
            migration_id=migration_code,
            source_name=migration.source_name,
            schema_file=schema_file,
            data_files=data_files,
            relationships_file=relationships_file,
            original_json_file=orig_json_path if include_orig else None,
            report_payload=report_payload,
            tables=[t.table_name for t in tables],
            total_exported_rows=sql_writer.total_rows_written,
            failed_records_count=migration.failed_documents,
            compress_sql_files=compress_sql,
        )
        report_payload["import_order_files"] = packaged.import_sql_files
        report_payload["sql_files_gzipped"] = compress_sql

        # Final post-ZIP verification BEFORE reporting 100% completion
        final_validation = validate_migration_export(
            tables=tables,
            relationships=relationships,
            source_document_count=migration.total_documents,
            extracted_document_count=migration.extracted_documents,
            transformed_document_count=migration.transformed_documents,
            exported_parent_rows=exported_parent_rows_total,
            failed_records=failed_records_all,
            skipped_records=skipped_records_all,
            schema_file=schema_file,
            data_files=data_files,
            relationships_file=relationships_file,
            zip_path=packaged.zip_path,
            include_checksums=include_checksums,
        )
        report_payload["validation"] = final_validation
        report_payload["package_size_bytes"] = packaged.file_size
        report_payload["package_filename"] = packaged.filename
        report_payload["package_checksum_sha256"] = packaged.checksum
        report_payload["package_files"] = packaged.included_files

        # Persist ExportPackage & MigrationReport
        retention_days = _get_retention_days(db)
        expires_at = _utcnow() + timedelta(days=retention_days)

        existing_pkg = migration.export_package
        if existing_pkg:
            existing_pkg.filename = packaged.filename
            existing_pkg.storage_path = str(packaged.zip_path)
            existing_pkg.file_size = packaged.file_size
            existing_pkg.checksum = packaged.checksum
            existing_pkg.status = "available"
            existing_pkg.expires_at = expires_at
            existing_pkg.deleted_at = None
            export_row = existing_pkg
        else:
            export_row = ExportPackage(
                migration_id=migration.id,
                filename=packaged.filename,
                storage_path=str(packaged.zip_path),
                file_size=packaged.file_size,
                checksum=packaged.checksum,
                status="available",
                expires_at=expires_at,
            )
            db.add(export_row)

        existing_report = migration.report
        if existing_report:
            existing_report.report_json = report_payload
            existing_report.validation_status = final_validation["validation_status"]
        else:
            db.add(
                MigrationReport(
                    migration_id=migration.id,
                    report_json=report_payload,
                    validation_status=final_validation["validation_status"],
                )
            )

        # NEVER label a migration with unresolved data failures as fully completed
        has_unresolved_errors = (
            migration.failed_documents > 0
            or final_validation["validation_status"] == "failed"
        )
        final_status = "completed_with_errors" if has_unresolved_errors else "completed"
        final_stage = (
            "Migration completed with errors (review report)"
            if has_unresolved_errors
            else "Migration completed"
        )

        migration.package_size = packaged.file_size
        migration.completed_at = _utcnow()
        if has_unresolved_errors:
            migration.error_summary = (
                f"{migration.failed_documents} record(s) failed conversion or validation checks require attention."
            )
        db.commit()
        db.refresh(export_row)

        # ONLY NOW report 100% completion (after ZIP creation & all validation checks passed)
        _publish_state(
            db,
            migration,
            status=final_status,
            stage=final_stage,
            progress_percent=100.0,
            started_monotonic=started_monotonic,
            export_id=export_row.id,
        )

        record_audit_log(
            db,
            user_id=migration.owner_id,
            action=f"migration.{final_status}",
            resource_type="migration",
            resource_id=migration.migration_id,
            metadata={
                "source_name": migration.source_name,
                "exported_documents": migration.exported_documents,
                "failed_documents": migration.failed_documents,
                "package_size": packaged.file_size,
                "validation_status": final_validation["validation_status"],
            },
        )
        create_notification(
            db,
            user_id=migration.owner_id,
            level="warning" if has_unresolved_errors else "success",
            title=(
                f"Migration {migration.migration_id} completed with errors"
                if has_unresolved_errors
                else f"Migration {migration.migration_id} ready for download"
            ),
            message=(
                f"Exported {migration.exported_documents:,} records from {migration.source_name}. "
                f"{migration.failed_documents} record(s) require review in the report."
                if has_unresolved_errors
                else f"Exported {migration.exported_documents:,} records from {migration.source_name} "
                f"into {packaged.filename}."
            ),
            resource_type="migration",
            resource_id=migration.migration_id,
        )

        return {
            "migration_id": migration_code,
            "status": final_status,
            "export_id": export_row.id,
            "package_size": packaged.file_size,
        }

    except InterruptedError:
        if migration is not None:
            migration.error_summary = "Migration was cancelled before completion."
            migration.completed_at = _utcnow()
            _publish_state(
                db,
                migration,
                status="cancelled",
                stage="Migration cancelled",
                started_monotonic=started_monotonic,
            )
            record_audit_log(
                db,
                user_id=migration.owner_id,
                action="migration.cancelled",
                resource_type="migration",
                resource_id=migration.migration_id,
            )
        return {"status": "cancelled"}

    except Exception as exc:
        safe_err = redact_sensitive_text(str(exc))
        logger.error("Migration pipeline failed: %s", safe_err)
        if migration is not None:
            migration.error_summary = safe_err[:2000]
            migration.completed_at = _utcnow()
            _publish_state(
                db,
                migration,
                status="failed",
                stage="Migration failed",
                started_monotonic=started_monotonic,
            )
            record_audit_log(
                db,
                user_id=migration.owner_id,
                action="migration.failed",
                resource_type="migration",
                resource_id=migration.migration_id,
                metadata={"error": safe_err[:500]},
            )
            create_notification(
                db,
                user_id=migration.owner_id,
                level="error",
                title=f"Migration {migration.migration_id} failed",
                message=safe_err[:300],
                resource_type="migration",
                resource_id=migration.migration_id,
            )
        return {"status": "failed", "error": safe_err}

    finally:
        if migration is not None:
            # Always clear ephemeral connection secrets immediately after job finishes
            progress_broker.clear_ephemeral_secret(migration.migration_id)
            progress_broker.clear_cancel_flag(migration.migration_id)
            if lock_acquired:
                progress_broker.release_migration_lock(migration.migration_id)
        if work_dir is not None and work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)
        db.close()
