from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.schemas.mongodb import ColumnMappingSchema, RelationshipMappingSchema, TableMappingSchema
from app.transformation.bson_types import classify_bson_type, infer_mysql_type

MYSQL_MAX_IDENT_LEN = 64
MYSQL_RESERVED_WORDS = {
    "select", "insert", "update", "delete", "from", "where", "table", "index", "key",
    "order", "group", "by", "values", "create", "drop", "alter", "database", "schema",
    "join", "left", "right", "inner", "outer", "on", "as", "and", "or", "not", "null",
    "true", "false", "default", "primary", "foreign", "references", "constraint", "check",
    "limit", "offset", "having", "union", "distinct", "case", "when", "then", "else", "end",
    "user", "status", "type", "value", "desc", "asc", "in", "is", "like", "between", "exists",
}


def sanitize_mysql_identifier(name: str, existing: set[str] | None = None, prefix_if_digit: str = "col_") -> str:
    """Convert any MongoDB field or collection name into a valid, safe MySQL identifier (<= 64 chars)."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip()).strip("_").lower()
    if not cleaned:
        cleaned = "field"
    if cleaned[0].isdigit():
        cleaned = f"{prefix_if_digit}{cleaned}"
    cleaned = cleaned[:MYSQL_MAX_IDENT_LEN]

    if existing is not None:
        base = cleaned
        counter = 1
        while cleaned in existing:
            suffix = f"_{counter}"
            cleaned = f"{base[: MYSQL_MAX_IDENT_LEN - len(suffix)]}{suffix}"
            counter += 1
        existing.add(cleaned)
    return cleaned


@dataclass
class FieldProfile:
    source_path: str
    bson_types: set[str] = field(default_factory=set)
    seen_count: int = 0
    null_count: int = 0
    max_string_len: int = 0
    sample_values: list[Any] = field(default_factory=list)
    object_id_samples: set[str] = field(default_factory=set)

    def observe(self, value: Any) -> None:
        self.seen_count += 1
        btype = classify_bson_type(value)
        self.bson_types.add(btype)
        if btype == "Null":
            self.null_count += 1
            return
        if btype == "String":
            self.max_string_len = max(self.max_string_len, len(value))
        elif btype == "ObjectId":
            if len(self.object_id_samples) < 200:
                self.object_id_samples.add(str(value))
        if len(self.sample_values) < 3:
            preview = str(value)
            if len(preview) > 80:
                preview = preview[:77] + "..."
            self.sample_values.append(preview)


def _singularize(name: str) -> str:
    if name.endswith("ies") and len(name) > 3:
        return name[:-3] + "y"
    if name.endswith("ses") and len(name) > 3:
        return name[:-2]
    if name.endswith("s") and not name.endswith("ss") and len(name) > 2:
        return name[:-1]
    return name


def build_schema_from_samples(
    collection_samples: list[dict[str, Any]],
    *,
    mapping_strategy: str = "relational",
    nested_object_strategy: str = "flatten",
    preserve_object_ids: bool = True,
    convert_nested_documents: bool = True,
    handle_arrays: str = "child_table",
    create_primary_keys: bool = True,
    create_relationships: bool = True,
    date_conversion: str = "utc_datetime3",
) -> tuple[list[TableMappingSchema], list[RelationshipMappingSchema], list[str]]:
    """Build proposed MySQL tables, columns, and clearly classified relationships from sampled docs."""
    tables: list[TableMappingSchema] = []
    relationships: list[RelationshipMappingSchema] = []
    warnings: list[str] = []
    used_table_names: set[str] = set()

    distinct_dbs = {item["database_name"] for item in collection_samples}
    multi_db = len(distinct_dbs) > 1

    # Track observed _id values per table to support evidence-based (not name-only) FK inference
    table_id_samples: dict[str, set[str]] = {}
    table_id_col_name: dict[str, str] = {}
    table_profiles_for_fk: list[tuple[str, dict[str, FieldProfile], dict[str, str]]] = []

    for item in collection_samples:
        db_name: str = item["database_name"]
        coll_name: str = item["collection_name"]
        docs = item["documents"]
        doc_count: int = item["document_count"]

        raw_table_name = f"{db_name}_{coll_name}" if multi_db else coll_name
        parent_table = sanitize_mysql_identifier(raw_table_name, used_table_names, prefix_if_digit="tbl_")

        parent_fields: dict[str, FieldProfile] = {}
        # Child array tracking: array_path -> {"has_objects": bool, "has_primitives": bool, "fields": dict, "item_count": int}
        array_children: dict[str, dict[str, Any]] = {}
        # Separate-table nested object tracking: nested_path -> {"fields": dict[str, FieldProfile], "count": int}
        nested_table_children: dict[str, dict[str, Any]] = {}
        id_samples: set[str] = set()
        docs_seen = 0

        effective_nested_strategy = (
            "json"
            if (mapping_strategy == "json" or not convert_nested_documents)
            else nested_object_strategy
        )

        def walk_doc(obj: dict[str, Any], prefix: str = "", depth: int = 0) -> None:
            for key, val in obj.items():
                path = f"{prefix}.{key}" if prefix else key
                if path == "_id":
                    prof = parent_fields.setdefault("_id", FieldProfile("_id"))
                    prof.observe(val)
                    if val is not None and len(id_samples) < 500:
                        id_samples.add(str(val))
                    continue

                btype = classify_bson_type(val)
                if btype == "NestedDocument":
                    if effective_nested_strategy == "separate_table" and depth == 0 and val:
                        nt = nested_table_children.setdefault(path, {"fields": {}, "count": 0})
                        nt["count"] += 1
                        for nk, nv in val.items():
                            np = nt["fields"].setdefault(nk, FieldProfile(nk))
                            np.observe(nv)
                    elif effective_nested_strategy == "flatten" and depth < 3 and val:
                        walk_doc(val, path, depth + 1)
                    else:
                        prof = parent_fields.setdefault(path, FieldProfile(path))
                        prof.observe(val)
                elif btype == "Array":
                    if handle_arrays == "child_table" and mapping_strategy == "relational" and depth <= 2:
                        child = array_children.setdefault(
                            path,
                            {
                                "has_objects": False,
                                "has_primitives": False,
                                "fields": {},
                                "item_count": 0,
                            },
                        )
                        for elem in val:
                            child["item_count"] += 1
                            if isinstance(elem, dict):
                                child["has_objects"] = True
                                for ek, ev in elem.items():
                                    ep = child["fields"].setdefault(ek, FieldProfile(ek))
                                    ep.observe(ev)
                            else:
                                child["has_primitives"] = True
                                ep = child["fields"].setdefault("value", FieldProfile("value"))
                                ep.observe(elem)
                    else:
                        prof = parent_fields.setdefault(path, FieldProfile(path))
                        prof.observe(val)
                else:
                    prof = parent_fields.setdefault(path, FieldProfile(path))
                    prof.observe(val)

        for doc in docs:
            if isinstance(doc, dict):
                docs_seen += 1
                walk_doc(doc)

        used_cols: set[str] = set()
        columns: list[ColumnMappingSchema] = []
        path_to_col: dict[str, str] = {}

        # Primary key / Source _id handling
        id_profile = parent_fields.get("_id")
        if preserve_object_ids:
            id_mysql_type = infer_mysql_type(
                id_profile.bson_types if id_profile else {"ObjectId"},
                is_source_id=True,
            )
            used_cols.add("id")
            path_to_col["_id"] = "id"
            columns.append(
                ColumnMappingSchema(
                    name="id",
                    source_path="_id",
                    bson_types=sorted(id_profile.bson_types) if id_profile else ["ObjectId"],
                    mysql_type=id_mysql_type,
                    nullable=False,
                    is_primary_key=create_primary_keys,
                    is_unique=True,
                    is_indexed=True,
                    is_source_id=True,
                    sample_values=id_profile.sample_values if id_profile else [],
                )
            )
            parent_pk_col = "id"
            parent_pk_type = id_mysql_type
        else:
            used_cols.add("id")
            columns.append(
                ColumnMappingSchema(
                    name="id",
                    source_path="__auto_id__",
                    bson_types=["Int64"],
                    mysql_type="BIGINT",
                    nullable=False,
                    is_primary_key=create_primary_keys,
                    is_unique=True,
                    is_indexed=True,
                    is_source_id=False,
                )
            )
            used_cols.add("source_mongo_id")
            path_to_col["_id"] = "source_mongo_id"
            src_id_type = infer_mysql_type(
                id_profile.bson_types if id_profile else {"ObjectId"},
                is_source_id=True,
            )
            columns.append(
                ColumnMappingSchema(
                    name="source_mongo_id",
                    source_path="_id",
                    bson_types=sorted(id_profile.bson_types) if id_profile else ["ObjectId"],
                    mysql_type=src_id_type,
                    nullable=False,
                    is_primary_key=False,
                    is_unique=True,
                    is_indexed=True,
                    is_source_id=True,
                    sample_values=id_profile.sample_values if id_profile else [],
                )
            )
            parent_pk_col = "id"
            parent_pk_type = "BIGINT"

        table_id_samples[parent_table] = id_samples
        table_id_col_name[parent_table] = "id" if preserve_object_ids else "source_mongo_id"

        total_sampled = max(1, docs_seen)
        for path, prof in sorted(parent_fields.items()):
            if path == "_id":
                continue
            col_name = sanitize_mysql_identifier(path.replace(".", "_"), used_cols)
            path_to_col[path] = col_name
            mysql_type = infer_mysql_type(
                prof.bson_types,
                max_string_len=prof.max_string_len,
                date_conversion=date_conversion,
            )
            # MongoDB is schema-less; keeping non-PK columns nullable prevents NOT NULL failures on sparse docs
            nullable = True
            columns.append(
                ColumnMappingSchema(
                    name=col_name,
                    source_path=path,
                    bson_types=sorted(prof.bson_types),
                    mysql_type=mysql_type,
                    nullable=nullable,
                    is_indexed=col_name.endswith("_id") and mysql_type in ("CHAR(24)", "INT", "BIGINT", "VARCHAR(128)"),
                    sample_values=prof.sample_values,
                )
            )

        tables.append(
            TableMappingSchema(
                table_name=parent_table,
                source_database=db_name,
                source_collection=coll_name,
                is_child_table=False,
                parent_table=None,
                array_field_path=None,
                estimated_rows=doc_count,
                columns=columns,
            )
        )
        table_profiles_for_fk.append((parent_table, parent_fields, path_to_col))

        # Generate child relational tables for arrays
        fk_col_base = f"{_singularize(parent_table)}_id"
        for nested_path, nested_info in sorted(nested_table_children.items()):
            nt_raw_name = f"{parent_table}_{nested_path.replace('.', '_')}"
            nt_table = sanitize_mysql_identifier(nt_raw_name, used_table_names, prefix_if_digit="tbl_")
            nt_used_cols: set[str] = set()
            nt_cols: list[ColumnMappingSchema] = []

            nt_used_cols.add("id")
            nt_cols.append(
                ColumnMappingSchema(
                    name="id",
                    source_path="__child_auto_id__",
                    bson_types=["Int64"],
                    mysql_type="BIGINT",
                    nullable=False,
                    is_primary_key=create_primary_keys,
                    is_unique=True,
                    is_indexed=True,
                )
            )
            fk_col_name = sanitize_mysql_identifier(fk_col_base, nt_used_cols)
            nt_cols.append(
                ColumnMappingSchema(
                    name=fk_col_name,
                    source_path="__parent_id__",
                    bson_types=["ObjectId"] if preserve_object_ids else ["Int64"],
                    mysql_type=parent_pk_type,
                    nullable=False,
                    is_unique=True,
                    is_indexed=True,
                )
            )
            for nk, np in sorted(nested_info["fields"].items()):
                c_name = sanitize_mysql_identifier(nk, nt_used_cols)
                c_type = infer_mysql_type(
                    np.bson_types,
                    max_string_len=np.max_string_len,
                    date_conversion=date_conversion,
                )
                nt_cols.append(
                    ColumnMappingSchema(
                        name=c_name,
                        source_path=nk,
                        bson_types=sorted(np.bson_types),
                        mysql_type=c_type,
                        nullable=True,
                        sample_values=np.sample_values,
                    )
                )

            tables.append(
                TableMappingSchema(
                    table_name=nt_table,
                    source_database=db_name,
                    source_collection=coll_name,
                    is_child_table=True,
                    parent_table=parent_table,
                    nested_object_path=nested_path,
                    estimated_rows=int((nested_info["count"] / max(1, docs_seen)) * doc_count) if docs_seen else 0,
                    columns=nt_cols,
                )
            )
            if create_relationships:
                relationships.append(
                    RelationshipMappingSchema(
                        id=f"rel_{nt_table}_{fk_col_name}_{parent_table}",
                        from_table=nt_table,
                        from_column=fk_col_name,
                        to_table=parent_table,
                        to_column=parent_pk_col,
                        confidence="detected",
                        reason=(
                            f"1:1 child relationship generated by normalizing nested document "
                            f"'{nested_path}' from '{coll_name}'."
                        ),
                        enabled=True,
                    )
                )

        for array_path, child_info in sorted(array_children.items()):
            child_raw_name = f"{parent_table}_{array_path.replace('.', '_')}"
            child_table = sanitize_mysql_identifier(child_raw_name, used_table_names, prefix_if_digit="tbl_")
            child_used_cols: set[str] = set()
            child_cols: list[ColumnMappingSchema] = []

            # Child surrogate PK
            child_used_cols.add("id")
            child_cols.append(
                ColumnMappingSchema(
                    name="id",
                    source_path="__child_auto_id__",
                    bson_types=["Int64"],
                    mysql_type="BIGINT",
                    nullable=False,
                    is_primary_key=create_primary_keys,
                    is_unique=True,
                    is_indexed=True,
                )
            )

            # Parent FK column
            fk_col_name = sanitize_mysql_identifier(fk_col_base, child_used_cols)
            child_cols.append(
                ColumnMappingSchema(
                    name=fk_col_name,
                    source_path="__parent_id__",
                    bson_types=["ObjectId"] if preserve_object_ids else ["Int64"],
                    mysql_type=parent_pk_type,
                    nullable=False,
                    is_indexed=True,
                )
            )

            # Array element index to preserve original ordering
            idx_col_name = sanitize_mysql_identifier("item_index", child_used_cols)
            child_cols.append(
                ColumnMappingSchema(
                    name=idx_col_name,
                    source_path="__array_index__",
                    bson_types=["Int32"],
                    mysql_type="INT",
                    nullable=False,
                )
            )

            child_fields: dict[str, FieldProfile] = child_info["fields"]
            if not child_fields:
                # Empty arrays observed in sample — keep a JSON/TEXT value column so non-empty items in full data are preserved
                val_col = sanitize_mysql_identifier("value", child_used_cols)
                child_cols.append(
                    ColumnMappingSchema(
                        name=val_col,
                        source_path="value",
                        bson_types=["String"],
                        mysql_type="JSON",
                        nullable=True,
                    )
                )
            else:
                for ek, ep in sorted(child_fields.items()):
                    c_name = sanitize_mysql_identifier(ek, child_used_cols)
                    c_type = infer_mysql_type(
                        ep.bson_types,
                        max_string_len=ep.max_string_len,
                        date_conversion=date_conversion,
                    )
                    child_cols.append(
                        ColumnMappingSchema(
                            name=c_name,
                            source_path=ek,
                            bson_types=sorted(ep.bson_types),
                            mysql_type=c_type,
                            nullable=True,
                            sample_values=ep.sample_values,
                        )
                    )

            est_child_rows = int(
                (child_info["item_count"] / max(1, docs_seen)) * doc_count
            ) if docs_seen else 0

            tables.append(
                TableMappingSchema(
                    table_name=child_table,
                    source_database=db_name,
                    source_collection=coll_name,
                    is_child_table=True,
                    parent_table=parent_table,
                    array_field_path=array_path,
                    estimated_rows=est_child_rows,
                    columns=child_cols,
                )
            )

            if create_relationships:
                relationships.append(
                    RelationshipMappingSchema(
                        id=f"rel_{child_table}_{fk_col_name}_{parent_table}",
                        from_table=child_table,
                        from_column=fk_col_name,
                        to_table=parent_table,
                        to_column=parent_pk_col,
                        confidence="detected",
                        reason=(
                            f"Direct parent-child relationship generated by normalizing array field "
                            f"'{array_path}' from '{coll_name}'."
                        ),
                        enabled=True,
                    )
                )

        if docs_seen == 0:
            warnings.append(
                f"Collection '{db_name}.{coll_name}' is empty; generated minimal schema with primary key only."
            )

    # Evidence-based cross-collection FK inference (ONLY when sampled ObjectId values actually overlap!)
    # Marked confidence='inferred' and enabled=False by default until user confirms.
    if create_relationships:
        for src_table, src_fields, path_to_col in table_profiles_for_fk:
            for path, prof in src_fields.items():
                if path == "_id" or not prof.object_id_samples:
                    continue
                col_name = path_to_col.get(path)
                if not col_name:
                    continue
                for target_table, target_ids in table_id_samples.items():
                    if target_table == src_table or not target_ids:
                        continue
                    overlap = prof.object_id_samples.intersection(target_ids)
                    if overlap:
                        ratio = len(overlap) / max(1, len(prof.object_id_samples))
                        if ratio >= 0.5:
                            target_col = table_id_col_name[target_table]
                            relationships.append(
                                RelationshipMappingSchema(
                                    id=f"rel_inf_{src_table}_{col_name}_{target_table}",
                                    from_table=src_table,
                                    from_column=col_name,
                                    to_table=target_table,
                                    to_column=target_col,
                                    confidence="inferred",
                                    reason=(
                                        f"{len(overlap)}/{len(prof.object_id_samples)} sampled ObjectId values in "
                                        f"'{src_table}.{col_name}' matched '_id' values in '{target_table}'. "
                                        f"Review and confirm before enabling FK constraint."
                                    ),
                                    enabled=False,
                                )
                            )

    return tables, relationships, warnings


def merge_full_scan_into_tables(
    existing_tables: list[TableMappingSchema],
    existing_relationships: list[RelationshipMappingSchema],
    discovered_tables: list[TableMappingSchema],
    discovered_relationships: list[RelationshipMappingSchema],
) -> tuple[list[TableMappingSchema], list[RelationshipMappingSchema]]:
    """Merge any fields, widened types, or child tables discovered during full extraction into approved schema.

    Preserves user edits (renamed tables/columns, explicit include=False exclusions, confirmed FKs)
    while guaranteeing ZERO late-appearing MongoDB fields or oversized strings are ever dropped.
    """
    tables = [t.model_copy(deep=True) for t in existing_tables]
    relationships = [r.model_copy(deep=True) for r in existing_relationships]

    parent_by_source: dict[tuple[str, str], TableMappingSchema] = {
        (t.source_database, t.source_collection): t
        for t in tables
        if not t.is_child_table
    }
    child_by_key: dict[tuple[str, str, str | None, str | None], TableMappingSchema] = {
        (t.source_database, t.source_collection, t.array_field_path, t.nested_object_path): t
        for t in tables
        if t.is_child_table
    }
    used_table_names = {t.table_name for t in tables}

    type_rank = {
        "CHAR(24)": 1,
        "CHAR(36)": 1,
        "BOOLEAN": 1,
        "INT": 2,
        "BIGINT": 3,
        "DOUBLE": 4,
        "DECIMAL(38,10)": 5,
        "DATETIME(3)": 5,
        "VARCHAR(128)": 6,
        "VARCHAR(255)": 7,
        "VARCHAR(512)": 8,
        "VARCHAR(1024)": 9,
        "TEXT": 10,
        "LONGTEXT": 11,
        "JSON": 12,
        "LONGBLOB": 12,
    }

    def _merge_columns(target_tbl: TableMappingSchema, disc_tbl: TableMappingSchema) -> None:
        by_path = {c.source_path: c for c in target_tbl.columns}
        used_cols = {c.name for c in target_tbl.columns}
        for dcol in disc_tbl.columns:
            if dcol.source_path in by_path:
                ecol = by_path[dcol.source_path]
                if not ecol.is_primary_key:
                    cur_rank = type_rank.get(ecol.mysql_type.upper(), 7)
                    new_rank = type_rank.get(dcol.mysql_type.upper(), 7)
                    if new_rank > cur_rank and (
                        "CHAR" in ecol.mysql_type.upper()
                        or "TEXT" in ecol.mysql_type.upper()
                        or dcol.mysql_type.upper()
                        in ("TEXT", "LONGTEXT", "JSON", "BIGINT", "DOUBLE", "DECIMAL(38,10)")
                    ):
                        ecol.mysql_type = dcol.mysql_type
                    ecol.nullable = True
                ecol.bson_types = sorted(set(ecol.bson_types) | set(dcol.bson_types))
            else:
                new_col = dcol.model_copy(deep=True)
                new_col.name = sanitize_mysql_identifier(new_col.name, used_cols)
                new_col.nullable = True
                target_tbl.columns.append(new_col)

    for dtbl in discovered_tables:
        if not dtbl.is_child_table:
            target = parent_by_source.get((dtbl.source_database, dtbl.source_collection))
            if target is not None:
                _merge_columns(target, dtbl)
            else:
                added = dtbl.model_copy(deep=True)
                added.table_name = sanitize_mysql_identifier(
                    added.table_name, used_table_names, prefix_if_digit="tbl_"
                )
                tables.append(added)
                parent_by_source[(added.source_database, added.source_collection)] = added
        else:
            key = (
                dtbl.source_database,
                dtbl.source_collection,
                dtbl.array_field_path,
                dtbl.nested_object_path,
            )
            target_child = child_by_key.get(key)
            if target_child is not None:
                _merge_columns(target_child, dtbl)
            else:
                added_child = dtbl.model_copy(deep=True)
                parent = parent_by_source.get((dtbl.source_database, dtbl.source_collection))
                if parent is not None:
                    added_child.parent_table = parent.table_name
                added_child.table_name = sanitize_mysql_identifier(
                    added_child.table_name, used_table_names, prefix_if_digit="tbl_"
                )
                tables.append(added_child)
                child_by_key[key] = added_child

    existing_rel_sigs = {(r.from_table, r.from_column, r.to_table, r.to_column) for r in relationships}
    for drel in discovered_relationships:
        sig = (drel.from_table, drel.from_column, drel.to_table, drel.to_column)
        if sig not in existing_rel_sigs and drel.confidence == "detected":
            if drel.from_table in used_table_names and drel.to_table in used_table_names:
                relationships.append(drel.model_copy(deep=True))
                existing_rel_sigs.add(sig)

    return tables, relationships
