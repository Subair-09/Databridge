from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from pymongo.errors import OperationFailure, PyMongoError

from app.core.logging import redact_sensitive_text
from app.mongodb.client import MongoConnectionError, ReadOnlyMongoClient, open_readonly_mongo
from app.schemas.mongodb import CollectionInfo, DatabaseInfo, TestConnectionResponse

logger = logging.getLogger(__name__)

SYSTEM_DATABASES = {"admin", "local", "config"}


def _inspect_single_collection(db: Any, db_name: str, coll_name: str) -> CollectionInfo:
    coll = db[coll_name]
    doc_count = 0
    try:
        doc_count = int(coll.estimated_document_count())
    except Exception:
        try:
            doc_count = int(coll.count_documents({}))
        except Exception:
            doc_count = 0
    return CollectionInfo(
        database_name=db_name,
        collection_name=coll_name,
        document_count=doc_count,
        size_bytes=None,
        avg_obj_size=None,
        capped=False,
    )


def _list_collections_for_db(client: ReadOnlyMongoClient, db_name: str) -> list[CollectionInfo]:
    db = client.get_database(db_name)
    try:
        names = sorted(
            n for n in db.list_collection_names()
            if not n.startswith("system.")
        )
    except OperationFailure as exc:
        logger.warning("Cannot list collections in database '%s': %s", db_name, redact_sensitive_text(str(exc)))
        return []

    if not names:
        return []

    if len(names) == 1:
        return [_inspect_single_collection(db, db_name, names[0])]

    with ThreadPoolExecutor(max_workers=min(10, len(names))) as pool:
        results = list(pool.map(lambda cn: _inspect_single_collection(db, db_name, cn), names))
    return sorted(results, key=lambda c: c.collection_name)


def discover_databases_with_client(
    client: ReadOnlyMongoClient,
    include_collections: bool = True,
) -> tuple[list[DatabaseInfo], list[str]]:
    warnings: list[str] = []
    databases: list[DatabaseInfo] = []
    raw_dbs: list[dict[str, Any]] = []

    try:
        # list_databases provides sizeOnDisk when authorized
        raw_dbs = list(client.raw_client.list_databases())
    except OperationFailure:
        # Restricted user scoped to a single database (very common on MongoDB Atlas)
        if client.parsed.default_database:
            warnings.append(
                f"User lacks cluster-wide listDatabases permission; scoped to default database "
                f"'{client.parsed.default_database}'."
            )
            raw_dbs = [{"name": client.parsed.default_database, "sizeOnDisk": None, "empty": False}]
        else:
            try:
                names = client.raw_client.list_database_names()
                raw_dbs = [{"name": n, "sizeOnDisk": None, "empty": False} for n in names]
            except PyMongoError as exc:
                raise MongoConnectionError(
                    "Connected to MongoDB, but the authenticated user lacks permission to list databases. "
                    "Specify a default database in the URI (e.g. mongodb+srv://.../mydb) or grant read permissions."
                ) from exc
    except Exception:
        # Fallback for mongomock or drivers lacking list_databases()
        names = client.raw_client.list_database_names()
        raw_dbs = [{"name": n, "sizeOnDisk": None, "empty": False} for n in names]

    user_entries = [
        entry
        for entry in sorted(raw_dbs, key=lambda d: d.get("name", ""))
        if entry.get("name") and entry.get("name") not in SYSTEM_DATABASES
    ]

    collections_by_db: dict[str, list[CollectionInfo]] = {}
    if include_collections and user_entries:
        if len(user_entries) > 1:
            with ThreadPoolExecutor(max_workers=min(6, len(user_entries))) as pool:
                futs = {
                    pool.submit(_list_collections_for_db, client, e["name"]): e["name"]
                    for e in user_entries
                }
                for fut, db_name in futs.items():
                    collections_by_db[db_name] = fut.result()
        else:
            only_name = user_entries[0]["name"]
            collections_by_db[only_name] = _list_collections_for_db(client, only_name)

    for entry in user_entries:
        db_name = entry["name"]
        collections = collections_by_db.get(db_name, [])
        size_val = entry.get("sizeOnDisk")
        databases.append(
            DatabaseInfo(
                name=db_name,
                size_on_disk=int(size_val) if size_val is not None else None,
                empty=bool(entry.get("empty", len(collections) == 0)),
                collection_count=len(collections),
                collections=collections,
            )
        )

    return databases, warnings


def test_mongo_connection(uri: str) -> TestConnectionResponse:
    with open_readonly_mongo(uri) as client:
        client.ping()
        meta = client.get_server_metadata()
        databases, warnings = discover_databases_with_client(client, include_collections=True)

        # Verify read access on at least one collection when collections exist
        read_verified = True
        first_checked = False
        for db_info in databases:
            for coll in db_info.collections:
                try:
                    _ = client.get_database(db_info.name)[coll.collection_name].find_one({}, {"_id": 1})
                    first_checked = True
                    break
                except OperationFailure as exc:
                    read_verified = False
                    warnings.append(
                        f"Read verification failed on '{db_info.name}.{coll.collection_name}': "
                        f"{redact_sensitive_text(str(exc))}"
                    )
                    first_checked = True
                    break
            if first_checked:
                break

        if not meta["snapshot_supported"]:
            warnings.append(
                "Source deployment does not report replica-set/sharded snapshot read support. "
                "Long-running exports on actively changing databases may not reflect a single point-in-time snapshot."
            )

        return TestConnectionResponse(
            connected=True,
            read_only_verified=read_verified,
            server_version=meta.get("server_version"),
            deployment_type=meta.get("deployment_type", "standalone"),
            snapshot_supported=bool(meta.get("snapshot_supported", False)),
            masked_host=client.parsed.masked_host,
            database_count=len(databases),
            databases=databases,
            warnings=warnings,
            message=(
                f"Read-only connection verified on {client.parsed.masked_host}. "
                f"Discovered {len(databases)} database(s)."
            ),
        )


def discover_databases(uri: str) -> list[DatabaseInfo]:
    with open_readonly_mongo(uri) as client:
        client.ping()
        databases, _ = discover_databases_with_client(client, include_collections=True)
        return databases


def discover_collections(uri: str, database_names: list[str]) -> list[CollectionInfo]:
    with open_readonly_mongo(uri) as client:
        client.ping()
        results: list[CollectionInfo] = []
        for db_name in database_names:
            if db_name in SYSTEM_DATABASES:
                continue
            results.extend(_list_collections_for_db(client, db_name))
        return results
