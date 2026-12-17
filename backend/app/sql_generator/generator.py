from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, IO, Optional

from app.schemas.mongodb import ColumnMappingSchema, RelationshipMappingSchema, TableMappingSchema
from app.sql_generator.escaper import format_sql_value, quote_identifier
from app.transformation.schema_mapper import sanitize_mysql_identifier

UNINDEXABLE_TYPES = ("TEXT", "MEDIUMTEXT", "LONGTEXT", "JSON", "BLOB", "LONGBLOB", "MEDIUMBLOB")
MYSQL_SAFE_INLINE_ROW_BYTES = 45000  # Keep well under MySQL's 65,535-byte max row size (utf8mb4 = 4 bytes/char)


def _estimate_inline_bytes(mysql_type: str) -> int:
    upper = mysql_type.upper()
    m = re.match(r"^(?:VAR)?CHAR\((\d+)\)$", upper)
    if m:
        return int(m.group(1)) * 4 + 2
    if any(t in upper for t in UNINDEXABLE_TYPES):
        return 24
    return 16


def _apply_mysql_row_size_guard(columns: list[ColumnMappingSchema]) -> list[ColumnMappingSchema]:
    """Automatically promote non-indexed VARCHAR columns to TEXT if a wide table approaches MySQL's 65,535-byte limit."""
    total_bytes = sum(_estimate_inline_bytes(c.mysql_type) for c in columns)
    if total_bytes <= MYSQL_SAFE_INLINE_ROW_BYTES:
        return columns

    guarded = [c.model_copy(deep=False) for c in columns]
    for col in guarded:
        if total_bytes <= MYSQL_SAFE_INLINE_ROW_BYTES:
            break
        upper = col.mysql_type.upper()
        if (
            upper.startswith("VARCHAR(")
            and not col.is_primary_key
            and not col.is_unique
            and not col.is_indexed
        ):
            before = _estimate_inline_bytes(upper)
            col.mysql_type = "TEXT"
            total_bytes -= (before - 24)
    return guarded


@dataclass
class GeneratedSqlArtifacts:
    schema_file: Path
    data_files: list[Path] = field(default_factory=list)
    relationships_file: Optional[Path] = None
    table_row_counts: dict[str, int] = field(default_factory=dict)
    total_rows_written: int = 0


def _is_indexable(mysql_type: str) -> bool:
    upper = mysql_type.upper()
    return not any(t in upper for t in UNINDEXABLE_TYPES)


def _column_ddl(col: ColumnMappingSchema) -> str:
    parts = [quote_identifier(col.name), col.mysql_type.upper()]
    parts.append("NOT NULL" if not col.nullable else "NULL")
    if col.default_value is not None:
        parts.append(f"DEFAULT {col.default_value}")
    return "  " + " ".join(parts)


def generate_schema_sql(
    output_dir: Path,
    tables: list[TableMappingSchema],
    *,
    migration_id: str,
    source_name: str,
) -> Path:
    """Write schema.sql with utf8mb4 InnoDB CREATE TABLE statements ordered parent-before-child."""
    output_dir.mkdir(parents=True, exist_ok=True)
    schema_path = output_dir / "schema.sql"

    ordered_tables = [t for t in tables if not t.is_child_table] + [t for t in tables if t.is_child_table]
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines: list[str] = [
        "-- =============================================================================",
        "-- DataBridge MySQL Schema Export (phpMyAdmin / cPanel Compatible)",
        f"-- Migration ID : {migration_id}",
        f"-- Source       : {source_name}",
        f"-- Generated At : {now_iso}",
        "-- =============================================================================",
        "",
        "SET NAMES utf8mb4;",
        "SET time_zone = '+00:00';",
        "SET sql_mode = 'NO_AUTO_VALUE_ON_ZERO';",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "",
    ]

    for tbl in ordered_tables:
        active_cols = _apply_mysql_row_size_guard([c for c in tbl.columns if c.include])
        if not active_cols:
            continue

        table_ident = quote_identifier(tbl.table_name)
        lines.append(f"-- Table: {tbl.table_name} (Source: {tbl.source_database}.{tbl.source_collection})")
        lines.append(f"CREATE TABLE IF NOT EXISTS {table_ident} (")

        col_defs: list[str] = [_column_ddl(col) for col in active_cols]
        pk_cols = [c for c in active_cols if c.is_primary_key]
        if pk_cols:
            pk_list = ", ".join(quote_identifier(c.name) for c in pk_cols)
            col_defs.append(f"  PRIMARY KEY ({pk_list})")

        used_idx_names: set[str] = set()
        for col in active_cols:
            if col.is_primary_key:
                continue
            if not _is_indexable(col.mysql_type):
                continue
            if col.is_unique:
                idx_name = sanitize_mysql_identifier(f"uq_{tbl.table_name}_{col.name}", used_idx_names)
                col_defs.append(f"  UNIQUE KEY {quote_identifier(idx_name)} ({quote_identifier(col.name)})")
            elif col.is_indexed:
                idx_name = sanitize_mysql_identifier(f"idx_{tbl.table_name}_{col.name}", used_idx_names)
                col_defs.append(f"  KEY {quote_identifier(idx_name)} ({quote_identifier(col.name)})")

        lines.append(",\n".join(col_defs))
        lines.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci ROW_FORMAT=DYNAMIC;")
        lines.append("")

    lines.append("SET FOREIGN_KEY_CHECKS = 1;")
    lines.append("")

    schema_path.write_text("\n".join(lines), encoding="utf-8")
    return schema_path


def generate_relationships_sql(
    output_dir: Path,
    relationships: list[RelationshipMappingSchema],
    tables: list[TableMappingSchema],
    *,
    migration_id: str,
) -> Optional[Path]:
    """Generate relationships.sql for enabled/confirmed foreign-key constraints."""
    enabled_rels = [r for r in relationships if r.enabled]
    if not enabled_rels:
        return None

    table_col_map: dict[str, set[str]] = {
        t.table_name: {c.name for c in t.columns if c.include}
        for t in tables
    }

    valid_rels: list[RelationshipMappingSchema] = []
    for rel in enabled_rels:
        if (
            rel.from_table in table_col_map
            and rel.to_table in table_col_map
            and rel.from_column in table_col_map[rel.from_table]
            and rel.to_column in table_col_map[rel.to_table]
        ):
            valid_rels.append(rel)

    if not valid_rels:
        return None

    rel_path = output_dir / "relationships.sql"
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    used_fk_names: set[str] = set()

    lines: list[str] = [
        "-- =============================================================================",
        "-- DataBridge MySQL Foreign-Key Relationships",
        f"-- Migration ID : {migration_id}",
        f"-- Generated At : {now_iso}",
        "-- Import AFTER schema.sql and all data SQL files.",
        "-- =============================================================================",
        "",
        "SET NAMES utf8mb4;",
        "SET FOREIGN_KEY_CHECKS = 1;",
        "",
    ]

    for rel in valid_rels:
        fk_name = sanitize_mysql_identifier(
            f"fk_{rel.from_table}_{rel.from_column}",
            used_fk_names,
        )
        lines.append(f"-- Confidence: {rel.confidence} | {rel.reason}")
        lines.append(
            f"ALTER TABLE {quote_identifier(rel.from_table)}\n"
            f"  ADD CONSTRAINT {quote_identifier(fk_name)}\n"
            f"  FOREIGN KEY ({quote_identifier(rel.from_column)})\n"
            f"  REFERENCES {quote_identifier(rel.to_table)} ({quote_identifier(rel.to_column)})\n"
            f"  ON DELETE RESTRICT ON UPDATE CASCADE;"
        )
        lines.append("")

    rel_path.write_text("\n".join(lines), encoding="utf-8")
    return rel_path


class ChunkedSqlDataWriter:
    """Streams MySQL INSERT statements directly to size- and row-bounded SQL files.

    Avoids holding SQL text in memory and splits files to respect cPanel phpMyAdmin upload limits.
    """

    def __init__(
        self,
        output_dir: Path,
        tables: list[TableMappingSchema],
        *,
        migration_id: str,
        max_chunk_bytes: int = 16 * 1024 * 1024,
        max_chunk_rows: int = 10000,
        rows_per_insert: int = 200,
    ) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.migration_id = migration_id
        self.max_chunk_bytes = max(64 * 1024, max_chunk_bytes)
        self.max_chunk_rows = max(50, max_chunk_rows)
        self.rows_per_insert = max(1, min(rows_per_insert, 500))

        self._table_columns: dict[str, list[str]] = {
            t.table_name: [c.name for c in t.columns if c.include]
            for t in tables
        }
        self._chunk_index = 0
        self._current_file: Optional[IO[str]] = None
        self._current_path: Optional[Path] = None
        self._current_bytes = 0
        self._current_rows = 0
        self.data_files: list[Path] = []
        self.table_row_counts: dict[str, int] = {t.table_name: 0 for t in tables}
        self.total_rows_written = 0

    def _open_next_chunk(self) -> None:
        self._close_current_chunk()
        self._chunk_index += 1
        filename = f"data_{self._chunk_index:03d}.sql"
        path = self.output_dir / filename
        fh = path.open("w", encoding="utf-8", newline="\n")
        header = (
            "-- =============================================================================\n"
            f"-- DataBridge MySQL Data File #{self._chunk_index:03d}\n"
            f"-- Migration ID : {self.migration_id}\n"
            "-- =============================================================================\n\n"
            "SET NAMES utf8mb4;\n"
            "SET time_zone = '+00:00';\n"
            "SET FOREIGN_KEY_CHECKS = 0;\n"
            "START TRANSACTION;\n\n"
        )
        fh.write(header)
        self._current_file = fh
        self._current_path = path
        self._current_bytes = len(header.encode("utf-8"))
        self._current_rows = 0
        self.data_files.append(path)

    def _close_current_chunk(self) -> None:
        if self._current_file is not None:
            footer = "\nCOMMIT;\nSET FOREIGN_KEY_CHECKS = 1;\n"
            self._current_file.write(footer)
            self._current_file.close()
            self._current_file = None
            self._current_path = None

    def write_table_rows(self, table_name: str, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        cols = self._table_columns.get(table_name)
        if not cols:
            return 0

        col_list_sql = ", ".join(quote_identifier(c) for c in cols)
        insert_prefix = f"INSERT INTO {quote_identifier(table_name)} ({col_list_sql}) VALUES\n"
        written = 0

        for start in range(0, len(rows), self.rows_per_insert):
            slice_rows = rows[start : start + self.rows_per_insert]
            value_tuples: list[str] = []
            for row in slice_rows:
                vals = ", ".join(format_sql_value(row.get(c)) for c in cols)
                value_tuples.append(f"  ({vals})")
            stmt = insert_prefix + ",\n".join(value_tuples) + ";\n\n"
            stmt_bytes = len(stmt.encode("utf-8"))

            if self._current_file is None:
                self._open_next_chunk()
            elif (
                self._current_rows > 0
                and (
                    self._current_bytes + stmt_bytes > self.max_chunk_bytes
                    or self._current_rows + len(slice_rows) > self.max_chunk_rows
                )
            ):
                self._open_next_chunk()

            assert self._current_file is not None
            self._current_file.write(stmt)
            self._current_bytes += stmt_bytes
            self._current_rows += len(slice_rows)
            written += len(slice_rows)

        self.table_row_counts[table_name] = self.table_row_counts.get(table_name, 0) + written
        self.total_rows_written += written
        return written

    def finalize(self) -> list[Path]:
        if not self.data_files:
            # Always emit at least an empty data.sql with valid transaction markers for consistency
            self._open_next_chunk()
            assert self._current_file is not None
            self._current_file.write("-- No rows to insert.\n")
        self._close_current_chunk()

        # Rename single chunk from data_001.sql to data.sql when splitting wasn't needed
        if len(self.data_files) == 1:
            single = self.data_files[0]
            canonical = self.output_dir / "data.sql"
            if single != canonical:
                single.replace(canonical)
                self.data_files = [canonical]

        return self.data_files
