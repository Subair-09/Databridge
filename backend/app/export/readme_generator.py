from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings


def _fmt_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"


def generate_readme_txt(
    *,
    migration_id: str,
    source_name: str,
    schema_file: Path,
    data_files: list[Path],
    relationships_file: Path | None,
    has_original_json: bool,
    total_exported_rows: int,
    failed_records_count: int,
    tables: list[str],
    complete_import_file: Path | None = None,
) -> str:
    settings = get_settings()
    warn_bytes = settings.phpmyadmin_warning_mb * 1024 * 1024
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    large_files = [
        f"{p.name} ({_fmt_bytes(p.stat().st_size)})"
        for p in [schema_file, *data_files, *([relationships_file] if relationships_file else [])]
        if p.exists() and p.stat().st_size >= warn_bytes
    ]

    lines = [
        "==============================================================================",
        "  DataBridge — MySQL Export Package (cPanel / phpMyAdmin Ready)",
        "  Extract. Transform. Migrate.",
        "==============================================================================",
        "",
        f"Migration ID      : {migration_id}",
        f"Source Database   : {source_name}",
        f"Generated At      : {now_iso}",
        f"Generated Tables  : {len(tables)} ({', '.join(tables)})",
        f"Exported SQL Rows : {total_exported_rows:,}",
        f"Failed Records    : {failed_records_count:,}",
        "",
        "IMPORTANT ARCHITECTURAL NOTICE",
        "------------------------------",
        "- DataBridge has NOT connected to or modified your cPanel MySQL server.",
        "- DataBridge ONLY read from your MongoDB source (your MongoDB data remains unchanged).",
        "- Follow the steps below to import these SQL files into your MySQL database.",
        "",
        "PACKAGE CONTENTS",
        "----------------",
        f"1. {schema_file.name}  — Table definitions (InnoDB, utf8mb4, primary keys, indexes)",
    ]

    step_num = 2
    for df in data_files:
        sz = _fmt_bytes(df.stat().st_size) if df.exists() else "0 B"
        lines.append(f"{step_num}. {df.name} ({sz})  — Data INSERT statements")
        step_num += 1

    if relationships_file and relationships_file.exists():
        lines.append(f"{step_num}. {relationships_file.name}  — Foreign-key constraints (import LAST)")
        step_num += 1

    if has_original_json:
        lines.append(
            f"{step_num}. original_documents.json  — Original MongoDB documents in Extended JSON "
            "(archival reference preserving exact BSON types)"
        )
        step_num += 1

    lines.append(f"{step_num}. migration-report.json  — Detailed extraction, transformation, and validation report")
    lines.append(f"{step_num + 1}. README.txt  — This import guide")
    lines.append("")

    if large_files:
        lines.extend(
            [
                "WARNING: PHPMYADMIN UPLOAD LIMIT NOTICE",
                "---------------------------------------",
                f"The following SQL file(s) exceed {settings.phpmyadmin_warning_mb} MB and may exceed",
                "default cPanel phpMyAdmin upload limits (commonly 50 MB or 128 MB):",
                *[f"  - {lf}" for lf in large_files],
                "Options if phpMyAdmin rejects the upload:",
                "  * Compress individual .sql files as .sql.gz (phpMyAdmin accepts gzipped SQL).",
                "  * Import via MySQL CLI over SSH: mysql -u DB_USER -p DB_NAME < schema.sql",
                "  * Re-run the migration in DataBridge with a smaller SQL chunk size.",
                "",
            ]
        )

    if failed_records_count > 0:
        lines.extend(
            [
                "ATTENTION: CONVERSION FAILURES DETECTED",
                "---------------------------------------",
                f"{failed_records_count} source document(s) could not be converted cleanly.",
                "Inspect migration-report.json before importing into production.",
                "",
            ]
        )

    has_gzipped = any(p.name.endswith(".gz") for p in [schema_file, *data_files])

    lines.extend(
        [
            "STEP-BY-STEP CPANEL & PHPMYADMIN IMPORT INSTRUCTIONS",
            "----------------------------------------------------",
            "1. Unzip this DataBridge export ZIP on your computer FIRST (do not upload the multi-file ZIP directly to phpMyAdmin).",
            *(
                [
                    "",
                    f"FASTEST OPTION (SINGLE-FILE IMPORT): Upload '{complete_import_file.name}' "
                    f"({_fmt_bytes(complete_import_file.stat().st_size)})",
                    "directly in phpMyAdmin -> Import tab to import ALL tables, ALL data, and ALL relationships in ONE upload!",
                    "(Do NOT decompress .sql.gz files — phpMyAdmin decompresses them automatically.)",
                    "",
                    "OR IMPORT STEP-BY-STEP (if your host's upload limit is smaller than complete_import.sql.gz):",
                ]
                if (complete_import_file and complete_import_file.exists())
                else []
            ),
            *(
                [
                    "   NOTE: Do NOT decompress individual '.sql.gz' files — phpMyAdmin natively accepts",
                    "   '.sql.gz' uploads so each file stays well under strict 2 MB shared-hosting upload limits!",
                ]
                if has_gzipped
                else []
            ),
            "2. Log in to your cPanel dashboard.",
            "3. Open 'MySQL Databases' (or 'Manage My Databases') and create a new MySQL database.",
            "4. Create a MySQL database user with a strong password.",
            "5. Assign the user to the new database with ALL PRIVILEGES.",
            "6. Open 'phpMyAdmin' from cPanel.",
            "7. In the left sidebar, click your newly created destination database.",
            "8. Click the 'Import' tab (keep Format set to SQL).",
            f"9. FIRST, upload and import '{schema_file.name}' to create all tables and indexes.",
            "10. NEXT, import the data file(s) one by one in exact numerical order:",
            *[f"     -> {df.name}" for df in data_files],
        ]
    )

    if relationships_file and relationships_file.exists():
        lines.append(
            f"11. FINALLY, import '{relationships_file.name}' to apply foreign-key constraints."
        )
        lines.append("12. Review 'migration-report.json' and verify row counts in phpMyAdmin.")
    else:
        lines.append("11. Review 'migration-report.json' and verify row counts in phpMyAdmin.")

    lines.extend(
        [
            "",
            "CONSISTENCY NOTE",
            "----------------",
            "If the source MongoDB database received concurrent writes during a long-running",
            "extraction, this package may not represent a single atomic point-in-time snapshot.",
            "Always verify critical business totals after import.",
            "",
        ]
    )

    return "\n".join(lines)
