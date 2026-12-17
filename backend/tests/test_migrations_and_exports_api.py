from __future__ import annotations

import gzip
import io
import time
import zipfile


TEST_URI = "mongodb://readonly:supersecret@localhost:27017/ecommerce_test"


def _auth_headers(client, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_end_to_end_migration_workflow(test_db_and_client, mock_mongo_client):
    client = test_db_and_client["client"]
    admin_headers = _auth_headers(client, "admin@databridge.test", "AdminPass123!")
    op_headers = _auth_headers(client, "operator@databridge.test", "OperatorPass123!")

    # Snapshot original MongoDB documents before migration
    before_customers = list(mock_mongo_client["ecommerce_test"]["customers"].find({}).sort("_id", 1))
    before_invoices = list(mock_mongo_client["ecommerce_test"]["invoices"].find({}).sort("_id", 1))

    # 1. Test Connection
    conn_res = client.post("/api/mongodb/test-connection", json={"uri": TEST_URI}, headers=admin_headers)
    assert conn_res.status_code == 200
    conn_body = conn_res.json()
    assert conn_body["connected"] is True
    assert "supersecret" not in str(conn_body)

    # 2. Inspect Schema
    inspect_res = client.post(
        "/api/mongodb/inspect-schema",
        json={
            "uri": TEST_URI,
            "collections": [
                {"database_name": "ecommerce_test", "collection_name": "customers"},
                {"database_name": "ecommerce_test", "collection_name": "invoices"},
            ],
            "mapping_strategy": "relational",
            "handle_arrays": "child_table",
        },
        headers=admin_headers,
    )
    assert inspect_res.status_code == 200
    schema_body = inspect_res.json()
    assert len(schema_body["tables"]) >= 4

    # 3. Create & Start Migration
    create_res = client.post(
        "/api/migrations",
        json={
            "uri": TEST_URI,
            "collections": [
                {"database_name": "ecommerce_test", "collection_name": "customers"},
                {"database_name": "ecommerce_test", "collection_name": "invoices"},
            ],
            "configuration": {
                "batch_size": 100,
                "mapping_strategy": "relational",
                "preserve_object_ids": True,
                "convert_nested_documents": True,
                "handle_arrays": "child_table",
                "create_primary_keys": True,
                "create_relationships": True,
                "include_original_json": True,
                "include_checksums": True,
                "tables": schema_body["tables"],
                "relationships": schema_body["relationships"],
            },
            "start_immediately": True,
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201
    mig_id = create_res.json()["migration_id"]
    assert "supersecret" not in str(create_res.json())

    # 4. Wait for background worker to finish & verify live progress endpoint
    progress = None
    for _ in range(60):
        p_res = client.get(f"/api/migrations/{mig_id}/progress", headers=admin_headers)
        assert p_res.status_code == 200
        progress = p_res.json()
        if progress["status"] in ("completed", "completed_with_errors", "failed"):
            break
        time.sleep(0.1)

    assert progress is not None
    assert progress["status"] == "completed", f"Unexpected status: {progress}"
    assert progress["progress_percent"] == 100.0
    assert progress["documents_processed"] == 5
    assert progress["successful_records"] == 5
    assert progress["failed_records"] == 0
    assert progress["export_id"] is not None

    export_id = progress["export_id"]

    # 5. Inspect Migration Report
    rep_res = client.get(f"/api/migrations/{mig_id}/report", headers=admin_headers)
    assert rep_res.status_code == 200
    rep = rep_res.json()
    assert rep["validation_status"] in ("passed", "passed_with_warnings")
    assert rep["report"]["counts"]["extracted_documents"] == 5
    assert rep["report"]["counts"]["exported_parent_records"] == 5

    # 6. Verify authorization: operator cannot access admin's export package or migration
    assert client.get(f"/api/migrations/{mig_id}", headers=op_headers).status_code == 403
    assert client.get(f"/api/exports/{export_id}/download", headers=op_headers).status_code == 403

    # 7. Download actual ZIP via authenticated endpoint AND via signed URL
    dl_res = client.get(f"/api/exports/{export_id}/download", headers=admin_headers)
    assert dl_res.status_code == 200
    assert dl_res.headers["content-type"] == "application/zip"
    assert len(dl_res.content) > 200

    with zipfile.ZipFile(io.BytesIO(dl_res.content), "r") as zf:
        assert zf.testzip() is None
        members = set(zf.namelist())
        assert "complete_import.sql.gz" in members
        assert "schema.sql" in members
        assert "data.sql.gz" in members
        assert "relationships.sql" in members
        assert "original_documents.json" in members
        assert "migration-report.json" in members
        assert "README.txt" in members
        sql_data = gzip.decompress(zf.read("data.sql.gz")).decode("utf-8")
        assert "John O\\'Connor" in sql_data
        assert "Lagos" in sql_data
        combined_sql = gzip.decompress(zf.read("complete_import.sql.gz")).decode("utf-8")
        assert "CREATE TABLE IF NOT EXISTS `customers`" in combined_sql
        assert "John O\\'Connor" in combined_sql
        assert "ADD CONSTRAINT" in combined_sql

    signed_res = client.post(f"/api/exports/{export_id}/signed-url", headers=admin_headers)
    assert signed_res.status_code == 200
    signed_dl = client.get(signed_res.json()["download_url"])
    assert signed_dl.status_code == 200

    # 8. Verify Dashboard Overview, Activity, History, Download Centre, and Notifications
    ov = client.get("/api/dashboard/overview", headers=admin_headers).json()
    assert ov["total_migrations"] == 1
    assert ov["successful_migrations"] == 1
    assert ov["total_records_exported"] == 5
    assert ov["latest_export"]["export_id"] == export_id

    act = client.get("/api/dashboard/activity?days=14", headers=admin_headers).json()
    assert len(act["points"]) == 14

    hist = client.get(f"/api/migrations?search={mig_id}&status=completed", headers=admin_headers).json()
    assert hist["total"] == 1

    exp_list = client.get("/api/exports?status=available", headers=admin_headers).json()
    assert exp_list["counts"]["available"] == 1
    assert exp_list["items"][0]["download_count"] == 2
    assert "storage_path" not in exp_list["items"][0]

    notifs = client.get("/api/notifications", headers=admin_headers).json()
    assert notifs["unread_count"] >= 1

    # 9. Delete Export Package -> verify 410 Gone on subsequent download
    del_res = client.delete(f"/api/exports/{export_id}", headers=admin_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"
    assert client.get(f"/api/exports/{export_id}/download", headers=admin_headers).status_code == 410

    # 9b. Delete Migration -> verify unauthorized rejected, admin succeeds, subsequent GET 404
    assert client.delete(f"/api/migrations/{mig_id}", headers=op_headers).status_code == 403
    mig_del = client.delete(f"/api/migrations/{mig_id}", headers=admin_headers)
    assert mig_del.status_code == 200
    assert mig_del.json()["migration_id"] == mig_id
    assert client.get(f"/api/migrations/{mig_id}", headers=admin_headers).status_code == 404

    # 10. Confirm original MongoDB source data remained 100% untouched
    after_customers = list(mock_mongo_client["ecommerce_test"]["customers"].find({}).sort("_id", 1))
    after_invoices = list(mock_mongo_client["ecommerce_test"]["invoices"].find({}).sort("_id", 1))
    assert before_customers == after_customers
    assert before_invoices == after_invoices
