from __future__ import annotations

import gzip
import json
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from app.export.readme_generator import generate_readme_txt
from app.validation.validator import compute_sha256_file

GZIP_THRESHOLD_SCHEMA_BYTES = 1 * 1024 * 1024  # Compress schema/relationships only if >= 1 MB
COMPLETE_IMPORT_MAX_COMPRESSED_BYTES = 15 * 1024 * 1024  # Include 1-file complete_import.sql.gz if <= 15 MB


@dataclass
class PackagedExport:
    zip_path: Path
    filename: str
    file_size: int
    checksum: str
    included_files: list[str]
    import_sql_files: list[str]
    has_complete_import: bool = False


def _gzip_sql_file(sql_path: Path) -> Path:
    gz_path = sql_path.with_name(f"{sql_path.name}.gz")
    with sql_path.open("rb") as f_in, gzip.open(gz_path, "wb", compresslevel=6) as f_out:
        shutil.copyfileobj(f_in, f_out, length=65536)
    # Verify gzip stream integrity before packaging
    with gzip.open(gz_path, "rb") as check_fh:
        while check_fh.read(65536):
            pass
    return gz_path


def _build_complete_import_gz(
    work_dir: Path,
    schema_file: Path,
    data_files: list[Path],
    relationships_file: Optional[Path],
) -> Optional[Path]:
    """Stream schema.sql + all data_*.sql + relationships.sql into one single complete_import.sql.gz."""
    combined_path = work_dir / "complete_import.sql.gz"
    ordered_sources = [schema_file, *data_files]
    if relationships_file and relationships_file.exists():
        ordered_sources.append(relationships_file)

    with gzip.open(combined_path, "wb", compresslevel=6) as out_gz:
        for idx, src in enumerate(ordered_sources):
            if idx > 0:
                out_gz.write(b"\n\n")
            with src.open("rb") as f_in:
                shutil.copyfileobj(f_in, out_gz, length=65536)

    if combined_path.stat().st_size > COMPLETE_IMPORT_MAX_COMPRESSED_BYTES:
        combined_path.unlink(missing_ok=True)
        return None
    return combined_path


def create_export_zip(
    *,
    output_zip_path: Path,
    migration_id: str,
    source_name: str,
    schema_file: Path,
    data_files: list[Path],
    relationships_file: Optional[Path],
    original_json_file: Optional[Path],
    report_payload: dict[str, Any],
    tables: list[str],
    total_exported_rows: int,
    failed_records_count: int,
    compress_sql_files: bool = False,
) -> PackagedExport:
    """Stream all SQL files, report, README, and optional original JSON archive into a validated ZIP.

    When compress_sql_files=True, data SQL files (and any >1 MB DDL files) are individually gzipped
    as .sql.gz so each file uploads directly into cPanel phpMyAdmin even under strict 2 MB PHP limits.
    """
    output_zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = output_zip_path.with_suffix(".zip.tmp")

    packaged_schema = (
        _gzip_sql_file(schema_file)
        if (compress_sql_files and schema_file.stat().st_size >= GZIP_THRESHOLD_SCHEMA_BYTES)
        else schema_file
    )
    packaged_data_files = [
        _gzip_sql_file(df) if compress_sql_files else df
        for df in data_files
    ]
    packaged_rels = (
        _gzip_sql_file(relationships_file)
        if (
            relationships_file
            and relationships_file.exists()
            and compress_sql_files
            and relationships_file.stat().st_size >= GZIP_THRESHOLD_SCHEMA_BYTES
        )
        else relationships_file
    )

    import_sql_files = [packaged_schema.name, *[f.name for f in packaged_data_files]]
    if packaged_rels and packaged_rels.exists():
        import_sql_files.append(packaged_rels.name)

    complete_import_gz: Optional[Path] = None
    if compress_sql_files:
        complete_import_gz = _build_complete_import_gz(
            schema_file.parent,
            schema_file,
            data_files,
            relationships_file,
        )

    report_payload = dict(report_payload)
    report_payload["import_order_files"] = import_sql_files
    report_payload["sql_files_gzipped"] = compress_sql_files
    report_payload["complete_import_file"] = complete_import_gz.name if complete_import_gz else None

    readme_text = generate_readme_txt(
        migration_id=migration_id,
        source_name=source_name,
        schema_file=packaged_schema,
        data_files=packaged_data_files,
        relationships_file=packaged_rels,
        has_original_json=bool(original_json_file and original_json_file.exists()),
        total_exported_rows=total_exported_rows,
        failed_records_count=failed_records_count,
        tables=tables,
        complete_import_file=complete_import_gz,
    )

    included_files: list[str] = []

    with zipfile.ZipFile(tmp_zip, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        if complete_import_gz and complete_import_gz.exists():
            zf.write(complete_import_gz, arcname=complete_import_gz.name, compress_type=zipfile.ZIP_STORED)
            included_files.append(complete_import_gz.name)

        zf.write(packaged_schema, arcname=packaged_schema.name)
        included_files.append(packaged_schema.name)

        for df in packaged_data_files:
            # Already-compressed .gz files are stored without redundant double-deflation
            compress_type = zipfile.ZIP_STORED if df.suffix == ".gz" else zipfile.ZIP_DEFLATED
            zf.write(df, arcname=df.name, compress_type=compress_type)
            included_files.append(df.name)

        if packaged_rels and packaged_rels.exists():
            zf.write(packaged_rels, arcname=packaged_rels.name)
            included_files.append(packaged_rels.name)

        if original_json_file and original_json_file.exists():
            zf.write(original_json_file, arcname="original_documents.json")
            included_files.append("original_documents.json")

        zf.writestr(
            "migration-report.json",
            json.dumps(report_payload, indent=2, default=str, ensure_ascii=False),
        )
        included_files.append("migration-report.json")

        zf.writestr("README.txt", readme_text)
        included_files.append("README.txt")

    # Verify ZIP integrity before moving into final export location
    with zipfile.ZipFile(tmp_zip, mode="r") as zf:
        bad = zf.testzip()
        if bad is not None:
            tmp_zip.unlink(missing_ok=True)
            raise RuntimeError(f"Export ZIP integrity check failed on member '{bad}'")

    tmp_zip.replace(output_zip_path)
    file_size = output_zip_path.stat().st_size
    checksum = compute_sha256_file(output_zip_path)

    return PackagedExport(
        zip_path=output_zip_path,
        filename=output_zip_path.name,
        file_size=file_size,
        checksum=checksum,
        included_files=included_files,
        import_sql_files=import_sql_files,
        has_complete_import=bool(complete_import_gz),
    )
