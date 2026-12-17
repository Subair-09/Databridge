from __future__ import annotations

from app.mongodb.client import open_readonly_mongo
from app.mongodb.discovery import (
    discover_collections,
    discover_databases,
    test_mongo_connection as run_mongo_connection_test,
)
from app.mongodb.extractor import MongoBatchExtractor, serialize_checkpoint_id
from app.mongodb.inspector import inspect_mongodb_schema
from app.schemas.mongodb import CollectionSelectionItem, InspectSchemaRequest


TEST_URI = "mongodb://readonly:testpass@localhost:27017/ecommerce_test"


def test_connection_and_discovery(mock_mongo_client):
    res = run_mongo_connection_test(TEST_URI)
    assert res.connected is True
    assert res.read_only_verified is True
    assert res.masked_host == "localhost:27017"
    assert "testpass" not in res.message

    db_names = {d.name for d in res.databases}
    assert "ecommerce_test" in db_names
    assert "analytics_test" in db_names
    assert "admin" not in db_names

    dbs = discover_databases(TEST_URI)
    assert len(dbs) >= 2

    colls = discover_collections(TEST_URI, ["ecommerce_test"])
    coll_map = {c.collection_name: c.document_count for c in colls}
    assert coll_map["customers"] == 3
    assert coll_map["invoices"] == 2


def test_schema_inspection_and_relationship_classification(mock_mongo_client):
    req = InspectSchemaRequest(
        uri=TEST_URI,
        collections=[
            CollectionSelectionItem(database_name="ecommerce_test", collection_name="customers"),
            CollectionSelectionItem(database_name="ecommerce_test", collection_name="invoices"),
        ],
        full_scan=True,
        mapping_strategy="relational",
        handle_arrays="child_table",
        create_relationships=True,
    )
    inspected = inspect_mongodb_schema(req)
    table_names = {t.table_name for t in inspected.tables}
    assert "customers" in table_names
    assert "invoices" in table_names
    assert "customers_orders" in table_names
    assert "customers_tags" in table_names
    assert inspected.sampled_documents == 5

    # Detected parent-child FK is enabled; inferred cross-collection FK is disabled by default until confirmed
    detected = [r for r in inspected.relationships if r.confidence == "detected"]
    inferred = [r for r in inspected.relationships if r.confidence == "inferred"]
    assert any(r.from_table == "customers_orders" and r.to_table == "customers" and r.enabled for r in detected)
    assert any(r.from_table == "invoices" and r.to_table == "customers" and not r.enabled for r in inferred)


def test_batched_extraction_and_checkpoint_recovery(mock_mongo_client):
    # Snapshot original docs before extraction
    original_docs = list(mock_mongo_client["ecommerce_test"]["customers"].find({}).sort("_id", 1))

    with open_readonly_mongo(TEST_URI) as client:
        extractor = MongoBatchExtractor(client, batch_size=2)
        batches = list(extractor.extract_batches("ecommerce_test", "customers"))
        assert len(batches) == 2
        assert len(batches[0].documents) == 2
        assert len(batches[1].documents) == 1

        # Simulate crash after batch 1 and resume from checkpoint
        checkpoint_id = serialize_checkpoint_id(batches[0].last_id)
        resumed_batches = list(
            extractor.extract_batches("ecommerce_test", "customers", resume_after_id=checkpoint_id)
        )
        assert len(resumed_batches) == 1
        assert len(resumed_batches[0].documents) == 1
        assert resumed_batches[0].documents[0]["_id"] == batches[1].documents[0]["_id"]

    # Source MongoDB data must remain 100% unchanged
    after_docs = list(mock_mongo_client["ecommerce_test"]["customers"].find({}).sort("_id", 1))
    assert original_docs == after_docs
