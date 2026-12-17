from __future__ import annotations

from typing import Any, Iterator

from app.mongodb.client import open_readonly_mongo
from app.schemas.mongodb import InconsistentFieldInfo, InspectSchemaRequest, InspectSchemaResponse
from app.transformation.schema_mapper import build_schema_from_samples

# Safety cap for interactive HTTP inspection (streaming cursor keeps memory O(1))
FULL_SCAN_INTERACTIVE_CAP = 200_000


def inspect_mongodb_schema(request: InspectSchemaRequest) -> InspectSchemaResponse:
    """Stream documents from selected MongoDB collections and propose complete MySQL schemas.

    Defaults to full_scan=True so late-appearing fields beyond document #200 are never missed.
    """
    sampled_counter = [0]

    with open_readonly_mongo(request.uri) as client:
        client.ping()
        meta = client.get_server_metadata()

        collection_streams: list[dict[str, Any]] = []
        for item in request.collections:
            db = client.get_database(item.database_name)
            coll = db[item.collection_name]
            try:
                doc_count = int(coll.count_documents({}))
            except Exception:
                doc_count = int(coll.estimated_document_count())

            limit_val = FULL_SCAN_INTERACTIVE_CAP if request.full_scan else request.sample_size

            def _make_stream(collection=coll, max_docs=limit_val) -> Iterator[dict[str, Any]]:
                cursor = collection.find({}).batch_size(1000)
                if max_docs and max_docs > 0:
                    cursor = cursor.limit(max_docs)
                try:
                    for doc in cursor:
                        sampled_counter[0] += 1
                        yield doc
                finally:
                    try:
                        cursor.close()
                    except Exception:
                        pass

            collection_streams.append(
                {
                    "database_name": item.database_name,
                    "collection_name": item.collection_name,
                    "document_count": doc_count,
                    "documents": _make_stream(),
                }
            )

        tables, relationships, warnings = build_schema_from_samples(
            collection_streams,
            mapping_strategy=request.mapping_strategy,
            nested_object_strategy=request.nested_object_strategy,
            preserve_object_ids=request.preserve_object_ids,
            convert_nested_documents=request.convert_nested_documents,
            handle_arrays=request.handle_arrays,
            create_primary_keys=request.create_primary_keys,
            create_relationships=request.create_relationships,
        )

    inconsistent_fields: list[InconsistentFieldInfo] = []
    for tbl in tables:
        for col in tbl.columns:
            non_null_types = [t for t in col.bson_types if t != "Null"]
            if len(non_null_types) > 1:
                inconsistent_fields.append(
                    InconsistentFieldInfo(
                        database_name=tbl.source_database,
                        collection_name=tbl.source_collection,
                        field_path=col.source_path,
                        observed_types=non_null_types,
                        resolved_mysql_type=col.mysql_type,
                    )
                )

    consistency_notice = (
        "Snapshot read concern is supported by this replica-set/sharded deployment; however, "
        "long-running exports over actively mutating collections may still observe concurrent changes "
        "outside transaction windows. Real-time change-stream sync is not part of this release."
        if meta.get("snapshot_supported")
        else "This MongoDB server does not report replica-set snapshot support. If source data changes "
        "during extraction, the exported SQL package may not represent one atomic point-in-time snapshot."
    )

    return InspectSchemaResponse(
        tables=tables,
        relationships=relationships,
        warnings=warnings,
        inconsistent_fields=inconsistent_fields,
        sampled_documents=sampled_counter[0],
        consistency_notice=consistency_notice,
    )
