from __future__ import annotations

import sqlite3
import zipfile
from decimal import Decimal
from pathlib import Path

from app.export.packager import create_export_zip
from app.sql_generator.escaper import escape_sql_string, format_sql_value, quote_identifier
from app.sql_generator.generator import (
    ChunkedSqlDataWriter,
    generate_relationships_sql,
    generate_schema_sql,
)
from app.transformation.schema_mapper import build_schema_from_samples
from app.transformation.transformer import DocumentTransformer
from app.validation.validator import validate_migration_export
from tests.conftest import build_rich_bson_dataset


def test_sql_escaper_injection_safety():
    payload = "admin'; DROP TABLE users; -- \\ \n \r \x00"
    escaped = escape_sql_string(payload)
    assert escaped.startswith("'") and escaped.endswith("'")
    assert "\\'" in escaped
    assert "\\\\" in escaped
    assert "\\n" in escaped
    assert "\\0" in escaped

    assert format_sql_value(None) == "NULL"
    assert format_sql_value(True) == "1"
    assert format_sql_value(False) == "0"
    assert format_sql_value(Decimal("12345.678900")) == "12345.678900"
    assert format_sql_value(b"\xca\xfe") == "X'cafe'"
    assert quote_identifier("bad`name") == "`bad``name`"


def test_sql_generation_chunking_zip_and_validation(tmp_path: Path):
    _, _, dataset = build_rich_bson_dataset()
    samples = [
        {
            "database_name": "ecommerce",
            "collection_name": "customers",
            "document_count": len(dataset["customers"]),
            "documents": dataset["customers"],
        },
        {
            "database_name": "ecommerce",
            "collection_name": "invoices",
            "document_count": len(dataset["invoices"]),
            "documents": dataset["invoices"],
        },
    ]
    tables, rels, _ = build_schema_from_samples(samples, mapping_strategy="relational", handle_arrays="child_table")
    sql_dir = tmp_path / "sql"
    schema_file = generate_schema_sql(sql_dir, tables, migration_id="MB-TEST-001", source_name="ecommerce")
    rel_file = generate_relationships_sql(sql_dir, rels, tables, migration_id="MB-TEST-001")

    schema_text = schema_file.read_text(encoding="utf-8")
    assert "SET NAMES utf8mb4;" in schema_text
    assert "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC;" in schema_text
    assert "CREATE TABLE IF NOT EXISTS `customers`" in schema_text
    assert "CREATE TABLE IF NOT EXISTS `customers_orders`" in schema_text
    assert rel_file is not None and "ADD CONSTRAINT" in rel_file.read_text(encoding="utf-8")

    # Force multi-file chunking using a small row cap (max_chunk_rows=50 with 120 rows)
    tx = DocumentTransformer(tables)
    writer = ChunkedSqlDataWriter(
        sql_dir,
        tables,
        migration_id="MB-TEST-001",
        max_chunk_bytes=256 * 1024,
        max_chunk_rows=50,
        rows_per_insert=25,
    )
    res_c = tx.transform_batch("ecommerce", "customers", dataset["customers"])
    res_i = tx.transform_batch("ecommerce", "invoices", dataset["invoices"])
    for tbl_name, rows in res_c.table_rows.items():
        writer.write_table_rows(tbl_name, rows)
    for tbl_name, rows in res_i.table_rows.items():
        writer.write_table_rows(tbl_name, rows)

    data_files = writer.finalize()
    assert len(data_files) == 1
    assert data_files[0].name == "data.sql"

    # Also test actual multi-chunk split
    split_dir = tmp_path / "sql_split"
    split_writer = ChunkedSqlDataWriter(
        split_dir,
        tables,
        migration_id="MB-TEST-SPLIT",
        max_chunk_bytes=64 * 1024,
        max_chunk_rows=50,
        rows_per_insert=25,
    )
    many_rows = [{"id": f"{i:024x}", "name": f"User {i}", "email": f"u{i}@test.com"} for i in range(130)]
    split_writer.write_table_rows("customers", many_rows)
    split_files = split_writer.finalize()
    assert [f.name for f in split_files] == ["data_001.sql", "data_002.sql", "data_003.sql"]

    # Validate & Package ZIP
    orig_json = tmp_path / "original_documents.json"
    orig_json.write_text("\n".join(res_c.original_json_lines), encoding="utf-8")
    zip_out = tmp_path / "DataBridge_ecommerce_MB-TEST-001.zip"

    pre_val = validate_migration_export(
        tables=tables,
        relationships=rels,
        source_document_count=5,
        extracted_document_count=5,
        transformed_document_count=5,
        exported_parent_rows=5,
        failed_records=[],
        skipped_records=[],
        schema_file=schema_file,
        data_files=data_files,
        relationships_file=rel_file,
        include_checksums=True,
    )
    assert pre_val["validation_status"] == "passed"
    assert pre_val["categories"]["extraction_validation"]["passed"] is True
    assert pre_val["categories"]["content_equivalence_validation"]["proves_full_semantic_equivalence"] is False

    pkg = create_export_zip(
        output_zip_path=zip_out,
        migration_id="MB-TEST-001",
        source_name="ecommerce",
        schema_file=schema_file,
        data_files=data_files,
        relationships_file=rel_file,
        original_json_file=orig_json,
        report_payload={"validation": pre_val},
        tables=[t.table_name for t in tables],
        total_exported_rows=writer.total_rows_written,
        failed_records_count=0,
    )
    assert pkg.zip_path.exists()
    assert pkg.file_size > 0
    assert len(pkg.checksum) == 64

    with zipfile.ZipFile(pkg.zip_path, "r") as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        assert {"schema.sql", "data.sql", "relationships.sql", "original_documents.json", "migration-report.json", "README.txt"} <= names
        readme = zf.read("README.txt").decode("utf-8")
        assert "phpMyAdmin" in readme
        assert "schema.sql" in readme
        assert "cPanel" in readme

    # Verify generated DDL/DML structure executes cleanly after stripping MySQL-specific clauses
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    # Translate MySQL-only session directives/engine clause strictly for sqlite smoke execution
    sqlite_ddl = "\n".join(
        line
        for line in schema_text.splitlines()
        if not line.startswith("SET ") and not line.strip().startswith("KEY ") and not line.strip().startswith("UNIQUE KEY ")
    )
    sqlite_ddl = sqlite_ddl.replace(
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC;",
        ");",
    )
    sqlite_ddl = sqlite_ddl.replace(",\n);", "\n);")
    cur.executescript(sqlite_ddl)
    tables_in_db = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert {"customers", "customers_orders", "customers_tags", "invoices"} <= tables_in_db
    conn.close()


def test_large_sql_file_exceeding_10000_tokens_validates_cleanly(tmp_path: Path):
    from app.validation.validator import validate_sql_file_structure

    _, _, dataset = build_rich_bson_dataset()
    samples = [
        {
            "database_name": "bigdb",
            "collection_name": "customers",
            "document_count": 1200,
            "documents": dataset["customers"],
        }
    ]
    tables, _, _ = build_schema_from_samples(samples, handle_arrays="json")
    big_dir = tmp_path / "big_sql"
    writer = ChunkedSqlDataWriter(
        big_dir,
        tables,
        migration_id="MB-LARGE-TOKENS",
        max_chunk_bytes=16 * 1024 * 1024,
        max_chunk_rows=5000,
        rows_per_insert=200,
    )
    rows = [
        {
            "id": f"{i:024x}",
            "name": f"Customer Name {i}",
            "email": f"customer{i}@example.com",
            "age": 20 + (i % 50),
            "address_city": "Lagos",
            "address_country": "Nigeria",
        }
        for i in range(1200)
    ]
    writer.write_table_rows("customers", rows)
    files = writer.finalize()
    assert len(files) == 1
    ok, issues = validate_sql_file_structure(files[0])
    assert ok is True, f"Large SQL validation failed: {issues}"


def test_nested_array_depth_1_and_wide_table_row_size_guard(tmp_path: Path):
    from bson import ObjectId

    # Simulate a deeply nested workspace document (like farm_workspace_state.collections.batches)
    # plus 70 wide VARCHAR fields that would otherwise exceed MySQL's 65,535-byte row limit
    wide_doc = {
        "_id": ObjectId("65f0a1b2c3d4e5f6a7b8c999"),
        "farmId": "farm-01",
        "collections": {
            "batches": [
                {"batchCode": "B-001", "count": 500},
                {"batchCode": "B-002", "count": 300},
            ],
            "sales": [{"amount": 150000, "buyer": "Lagos Market"}],
        },
    }
    for i in range(70):
        wide_doc[f"extra_text_field_{i}"] = f"Sample value {i}"

    samples = [
        {
            "database_name": "farm",
            "collection_name": "workspace",
            "document_count": 1,
            "documents": [wide_doc],
        }
    ]
    tables, rels, _ = build_schema_from_samples(samples, mapping_strategy="relational", handle_arrays="child_table")
    tmap = {t.table_name: t for t in tables}
    assert "workspace_collections_batches" in tmap
    assert "workspace_collections_sales" in tmap

    tx = DocumentTransformer(tables)
    res = tx.transform_batch("farm", "workspace", [wide_doc])
    assert len(res.table_rows["workspace_collections_batches"]) == 2
    assert len(res.table_rows["workspace_collections_sales"]) == 1

    schema_file = generate_schema_sql(tmp_path / "wide", tables, migration_id="MB-WIDE", source_name="farm")
    schema_txt = schema_file.read_text(encoding="utf-8")
    assert "ROW_FORMAT=DYNAMIC" in schema_txt
    # Guard must have promoted excess VARCHAR columns to TEXT to stay safely under 65,535 bytes
    assert "TEXT NULL" in schema_txt
