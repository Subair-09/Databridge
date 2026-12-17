from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Any

import sqlparse

from app.schemas.mongodb import RelationshipMappingSchema, TableMappingSchema


def compute_sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def validate_sql_file_structure(path: Path) -> tuple[bool, list[str]]:
    """Verify SQL file exists, is valid UTF-8, properly framed, and passes bounded SQL syntax checks.

    Streams large files line-by-line so memory stays O(1) and never hits sqlparse's 10,000-token ceiling.
    """
    issues: list[str] = []
    if not path.exists():
        return False, [f"SQL file missing: {path.name}"]
    size = path.stat().st_size
    if size == 0:
        return False, [f"SQL file is empty: {path.name}"]

    is_data_file = path.name.startswith("data")
    has_utf8mb4 = False
    has_start_tx = False
    has_commit = False
    executable_stmt_count = 0
    last_non_empty_line = ""
    sample_statements: list[str] = []
    current_stmt_lines: list[str] = []
    current_stmt_len = 0

    try:
        with path.open("r", encoding="utf-8") as fh:
            for raw_line in fh:
                stripped = raw_line.strip()
                if not stripped or stripped.startswith("--"):
                    continue
                last_non_empty_line = stripped
                if "SET NAMES utf8mb4" in stripped:
                    has_utf8mb4 = True
                if stripped == "START TRANSACTION;":
                    has_start_tx = True
                if stripped == "COMMIT;":
                    has_commit = True

                # Track statement termination and collect bounded samples for sqlparse
                if current_stmt_len < 16384:
                    current_stmt_lines.append(raw_line)
                    current_stmt_len += len(raw_line)

                if stripped.endswith(";"):
                    executable_stmt_count += 1
                    if len(sample_statements) < 20 and current_stmt_len <= 16384:
                        sample_statements.append("".join(current_stmt_lines))
                    current_stmt_lines = []
                    current_stmt_len = 0

        if not has_utf8mb4:
            issues.append(f"SQL file {path.name} is missing 'SET NAMES utf8mb4;' header.")
        if executable_stmt_count == 0:
            issues.append(f"SQL file {path.name} contains no executable SQL statements.")
        if last_non_empty_line and not last_non_empty_line.endswith(";"):
            issues.append(f"SQL file {path.name} appears truncated (does not end with ';').")
        if is_data_file and not (has_start_tx and has_commit):
            issues.append(f"Data SQL file {path.name} is missing START TRANSACTION / COMMIT framing.")

        # Validate sampled statements with sqlparse individually (staying well under 10k tokens per call)
        for stmt_text in sample_statements:
            parsed = [
                s for s in sqlparse.parse(stmt_text)
                if s.value.strip() and not s.value.strip().startswith("--")
            ]
            if not parsed:
                issues.append(f"SQL parse check found empty/invalid statement in {path.name}.")
                break
    except UnicodeDecodeError as exc:
        issues.append(f"SQL file {path.name} is not valid UTF-8: {exc}")
    except Exception as exc:
        issues.append(f"SQL parse error in {path.name}: {exc}")

    return len(issues) == 0, issues


def validate_migration_export(
    *,
    tables: list[TableMappingSchema],
    relationships: list[RelationshipMappingSchema],
    source_document_count: int,
    extracted_document_count: int,
    transformed_document_count: int,
    exported_parent_rows: int,
    failed_records: list[dict[str, Any]],
    skipped_records: list[dict[str, Any]],
    schema_file: Path,
    data_files: list[Path],
    relationships_file: Path | None,
    zip_path: Path | None = None,
    include_checksums: bool = True,
) -> dict[str, Any]:
    """Run comprehensive export validation while clearly distinguishing count vs content verification."""
    checks: list[dict[str, Any]] = []
    warnings: list[str] = []
    errors: list[str] = []

    # 1. Count validation: source vs extracted
    source_vs_extracted_ok = source_document_count == extracted_document_count
    checks.append(
        {
            "name": "source_vs_extracted_count",
            "category": "count_validation",
            "passed": source_vs_extracted_ok,
            "expected": source_document_count,
            "actual": extracted_document_count,
            "detail": (
                "Extracted document count matches pre-migration source count."
                if source_vs_extracted_ok
                else f"Source count ({source_document_count}) differs from extracted count ({extracted_document_count}). "
                "This may indicate concurrent writes during extraction."
            ),
        }
    )
    if not source_vs_extracted_ok:
        warnings.append(
            f"Source document count ({source_document_count}) differed from extracted count ({extracted_document_count})."
        )

    # 2. Count validation: extracted vs transformed + failed + skipped
    accounted = transformed_document_count + len(failed_records) + len(skipped_records)
    accounting_ok = accounted == extracted_document_count
    checks.append(
        {
            "name": "document_accounting",
            "category": "count_validation",
            "passed": accounting_ok,
            "expected": extracted_document_count,
            "actual": accounted,
            "detail": (
                "All extracted documents are accounted for (transformed + failed + skipped)."
                if accounting_ok
                else f"Unaccounted document discrepancy: extracted={extracted_document_count}, accounted={accounted}."
            ),
        }
    )
    if not accounting_ok:
        errors.append("Extracted document accounting mismatch detected.")

    # 3. Count validation: transformed vs exported parent rows
    transformed_vs_exported_ok = transformed_document_count == exported_parent_rows
    checks.append(
        {
            "name": "transformed_vs_exported_count",
            "category": "count_validation",
            "passed": transformed_vs_exported_ok,
            "expected": transformed_document_count,
            "actual": exported_parent_rows,
            "detail": (
                "Exported SQL parent row count matches transformed document count."
                if transformed_vs_exported_ok
                else f"Transformed ({transformed_document_count}) != exported SQL parent rows ({exported_parent_rows})."
            ),
        }
    )
    if not transformed_vs_exported_ok:
        errors.append("Transformed-to-exported SQL row count mismatch.")

    # 4. Failed conversion detection (NEVER label as fully passed if failed records exist)
    no_failed = len(failed_records) == 0
    checks.append(
        {
            "name": "failed_conversions_check",
            "category": "data_integrity",
            "passed": no_failed,
            "failed_count": len(failed_records),
            "skipped_count": len(skipped_records),
            "detail": (
                "Zero BSON-to-MySQL conversion failures."
                if no_failed
                else f"{len(failed_records)} document(s) failed conversion and require review."
            ),
        }
    )
    if not no_failed:
        errors.append(f"{len(failed_records)} record(s) failed transformation; review failed_records in report.")

    # 5. Generated table & FK definitions check
    table_names = {t.table_name for t in tables}
    bad_fks = [
        r.id for r in relationships
        if r.enabled and (r.from_table not in table_names or r.to_table not in table_names)
    ]
    fk_ok = len(bad_fks) == 0
    checks.append(
        {
            "name": "schema_and_relationship_definitions",
            "category": "schema_validation",
            "passed": fk_ok,
            "table_count": len(tables),
            "enabled_relationships": sum(1 for r in relationships if r.enabled),
            "detail": (
                "All enabled foreign keys reference valid generated tables."
                if fk_ok
                else f"Invalid relationship definitions found: {', '.join(bad_fks)}"
            ),
        }
    )
    if not fk_ok:
        errors.append("One or more foreign-key definitions reference missing tables.")

    # 6. Verify generated SQL files exist and parse structurally
    sql_files_to_check = [schema_file, *data_files]
    if relationships_file is not None:
        sql_files_to_check.append(relationships_file)

    file_checksums: dict[str, str] = {}
    sql_issues: list[str] = []
    for sql_f in sql_files_to_check:
        ok, issues = validate_sql_file_structure(sql_f)
        if not ok:
            sql_issues.extend(issues)
        elif include_checksums:
            file_checksums[sql_f.name] = compute_sha256_file(sql_f)

    sql_ok = len(sql_issues) == 0
    checks.append(
        {
            "name": "sql_files_existence_and_syntax",
            "category": "artifact_validation",
            "passed": sql_ok,
            "files_checked": [p.name for p in sql_files_to_check],
            "detail": "All generated SQL files exist, are valid UTF-8, and passed structural parse checks."
            if sql_ok
            else "; ".join(sql_issues),
        }
    )
    if not sql_ok:
        errors.extend(sql_issues)

    # 7. ZIP integrity check (when ZIP path supplied)
    zip_ok = True
    zip_checksum = None
    if zip_path is not None:
        if not zip_path.exists():
            zip_ok = False
            errors.append(f"Generated ZIP archive missing: {zip_path.name}")
        else:
            try:
                with zipfile.ZipFile(zip_path, "r") as zf:
                    bad_member = zf.testzip()
                    if bad_member is not None:
                        zip_ok = False
                        errors.append(f"ZIP CRC integrity check failed on member: {bad_member}")
                if zip_ok and include_checksums:
                    zip_checksum = compute_sha256_file(zip_path)
            except zipfile.BadZipFile as exc:
                zip_ok = False
                errors.append(f"Invalid ZIP archive: {exc}")

        checks.append(
            {
                "name": "zip_archive_integrity",
                "category": "artifact_validation",
                "passed": zip_ok,
                "checksum_sha256": zip_checksum,
                "detail": "ZIP archive passed CRC integrity verification."
                if zip_ok
                else "ZIP archive integrity verification failed.",
            }
        )

    if errors:
        status = "failed"
    elif warnings:
        status = "passed_with_warnings"
    else:
        status = "passed"

    return {
        "validation_status": status,
        "categories": {
            "extraction_validation": {
                "passed": source_vs_extracted_ok,
                "source_documents": source_document_count,
                "extracted_documents": extracted_document_count,
            },
            "transformation_validation": {
                "passed": accounting_ok and no_failed,
                "transformed_documents": transformed_document_count,
                "failed_records": len(failed_records),
                "skipped_records": len(skipped_records),
            },
            "export_integrity_validation": {
                "passed": transformed_vs_exported_ok and fk_ok and sql_ok and zip_ok,
                "exported_parent_rows": exported_parent_rows,
                "sql_files_verified": len(sql_files_to_check),
                "zip_verified": zip_ok if zip_path is not None else None,
            },
            "content_equivalence_validation": {
                "status": "checksum_and_archive_available" if include_checksums else "count_only",
                "proves_full_semantic_equivalence": False,
                "note": (
                    "File SHA-256 checksums verify artifact integrity; semantic equivalence after MySQL "
                    "import requires verifying imported tables against migration-report.json."
                ),
            },
        },
        "scope_disclaimer": (
            "Count validation confirms record counts across extraction, transformation, and SQL generation; "
            "it does not by itself prove semantic equivalence after MySQL import. "
            "File SHA-256 checksums and optional original_documents.json are provided for content verification."
        ),
        "checks": checks,
        "file_checksums_sha256": file_checksums,
        "zip_checksum_sha256": zip_checksum,
        "warnings": warnings,
        "errors": errors,
    }
