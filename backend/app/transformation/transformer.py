from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.schemas.mongodb import ColumnMappingSchema, TableMappingSchema
from app.transformation.bson_types import convert_bson_for_mysql, document_to_extended_json


@dataclass
class FailedRecord:
    database_name: str
    collection_name: str
    document_id: str
    table_name: str
    reason: str
    field_name: str | None = None
    unsupported_type: str | None = None


@dataclass
class BatchTransformResult:
    table_rows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    transformed_docs: int = 0
    failed_records: list[FailedRecord] = field(default_factory=list)
    skipped_records: list[FailedRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    original_json_lines: list[str] = field(default_factory=list)


def _extract_nested_path(doc: dict[str, Any], dot_path: str) -> Any:
    if dot_path in doc:
        return doc[dot_path]
    parts = dot_path.split(".")
    current: Any = doc
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


class DocumentTransformer:
    """Transforms batches of BSON documents into normalized MySQL table rows without silent drops."""

    def __init__(
        self,
        tables: list[TableMappingSchema],
        *,
        null_handling: str = "preserve_null",
        date_conversion: str = "utc_datetime3",
        include_original_json: bool = True,
    ) -> None:
        self.tables = tables
        self.null_handling = null_handling
        self.date_conversion = date_conversion
        self.include_original_json = include_original_json

        # Index parent and child tables per (db, collection)
        self._parent_by_source: dict[tuple[str, str], TableMappingSchema] = {}
        self._children_by_parent: dict[str, list[TableMappingSchema]] = {}
        for tbl in tables:
            if not tbl.is_child_table:
                self._parent_by_source[(tbl.source_database, tbl.source_collection)] = tbl
            elif tbl.parent_table:
                self._children_by_parent.setdefault(tbl.parent_table, []).append(tbl)

        # Monotonic surrogate ID counters across batches
        self._surrogate_counters: dict[str, int] = {t.table_name: 0 for t in tables}

    def _next_id(self, table_name: str) -> int:
        self._surrogate_counters[table_name] = self._surrogate_counters.get(table_name, 0) + 1
        return self._surrogate_counters[table_name]

    def transform_batch(
        self,
        database_name: str,
        collection_name: str,
        documents: list[dict[str, Any]],
    ) -> BatchTransformResult:
        result = BatchTransformResult()
        parent_table = self._parent_by_source.get((database_name, collection_name))
        if parent_table is None:
            for doc in documents:
                result.skipped_records.append(
                    FailedRecord(
                        database_name=database_name,
                        collection_name=collection_name,
                        document_id=str(doc.get("_id", "<missing>")),
                        table_name="<unmapped>",
                        reason="Collection was excluded or has no configured target table mapping.",
                    )
                )
            return result

        child_tables = self._children_by_parent.get(parent_table.table_name, [])
        active_parent_cols = [c for c in parent_table.columns if c.include]
        parent_rows = result.table_rows.setdefault(parent_table.table_name, [])

        for doc in documents:
            raw_doc_id = doc.get("_id")
            doc_id_str = str(raw_doc_id) if raw_doc_id is not None else "<missing-_id>"

            if self.include_original_json:
                try:
                    result.original_json_lines.append(
                        document_to_extended_json(
                            {
                                "_databridge_source_db": database_name,
                                "_databridge_source_collection": collection_name,
                                "document": doc,
                            }
                        )
                    )
                except Exception as exc:
                    result.warnings.append(
                        f"Could not archive Extended JSON for {database_name}.{collection_name} ({doc_id_str}): {exc}"
                    )

            try:
                parent_row: dict[str, Any] = {}
                parent_pk_val: Any = None

                for col in active_parent_cols:
                    if col.source_path == "__auto_id__":
                        val = self._next_id(parent_table.table_name)
                    else:
                        raw_val = _extract_nested_path(doc, col.source_path)
                        val, col_warns = convert_bson_for_mysql(
                            raw_val,
                            col.mysql_type,
                            null_handling=self.null_handling,
                            date_conversion=self.date_conversion,
                        )
                        result.warnings.extend(col_warns)
                    if not col.nullable and val is None:
                        raise ValueError(f"Required non-nullable column '{col.name}' evaluated to NULL")
                    parent_row[col.name] = val
                    if col.is_primary_key:
                        parent_pk_val = val

                if parent_pk_val is None:
                    parent_pk_val = parent_row.get("id", doc_id_str)

                # Transform child tables (nested objects + arrays) before committing parent row
                staged_children: list[tuple[str, list[dict[str, Any]]]] = []
                for child_tbl in child_tables:
                    active_child_cols = [c for c in child_tbl.columns if c.include]
                    if child_tbl.nested_object_path:
                        nested_val = _extract_nested_path(doc, child_tbl.nested_object_path)
                        if not isinstance(nested_val, dict) or len(nested_val) == 0:
                            continue
                        n_row: dict[str, Any] = {}
                        for col in active_child_cols:
                            if col.source_path == "__child_auto_id__":
                                c_val = self._next_id(child_tbl.table_name)
                            elif col.source_path == "__parent_id__":
                                c_val = parent_pk_val
                            else:
                                raw_nv = _extract_nested_path(nested_val, col.source_path)
                                c_val, c_warns = convert_bson_for_mysql(
                                    raw_nv,
                                    col.mysql_type,
                                    null_handling=self.null_handling,
                                    date_conversion=self.date_conversion,
                                )
                                result.warnings.extend(c_warns)
                            n_row[col.name] = c_val
                        staged_children.append((child_tbl.table_name, [n_row]))
                        continue

                    if not child_tbl.array_field_path:
                        continue
                    arr_val = _extract_nested_path(doc, child_tbl.array_field_path)
                    if not isinstance(arr_val, list) or len(arr_val) == 0:
                        continue

                    c_rows: list[dict[str, Any]] = []
                    for idx, elem in enumerate(arr_val):
                        c_row: dict[str, Any] = {}
                        for col in active_child_cols:
                            if col.source_path == "__child_auto_id__":
                                c_val = self._next_id(child_tbl.table_name)
                            elif col.source_path == "__parent_id__":
                                c_val = parent_pk_val
                            elif col.source_path == "__array_index__":
                                c_val = idx
                            elif isinstance(elem, dict):
                                raw_ev = _extract_nested_path(elem, col.source_path)
                                c_val, c_warns = convert_bson_for_mysql(
                                    raw_ev,
                                    col.mysql_type,
                                    null_handling=self.null_handling,
                                    date_conversion=self.date_conversion,
                                )
                                result.warnings.extend(c_warns)
                            else:
                                # Primitive array element
                                raw_ev = elem if col.source_path == "value" else None
                                c_val, c_warns = convert_bson_for_mysql(
                                    raw_ev,
                                    col.mysql_type,
                                    null_handling=self.null_handling,
                                    date_conversion=self.date_conversion,
                                )
                                result.warnings.extend(c_warns)
                            c_row[col.name] = c_val
                        c_rows.append(c_row)
                    staged_children.append((child_tbl.table_name, c_rows))

                parent_rows.append(parent_row)
                for child_name, c_rows in staged_children:
                    result.table_rows.setdefault(child_name, []).extend(c_rows)
                result.transformed_docs += 1

            except Exception as exc:
                # NEVER silently skip — record exact document failure reason
                result.failed_records.append(
                    FailedRecord(
                        database_name=database_name,
                        collection_name=collection_name,
                        document_id=doc_id_str,
                        table_name=parent_table.table_name,
                        reason=str(exc),
                    )
                )

        return result
