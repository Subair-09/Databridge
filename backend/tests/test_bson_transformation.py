from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from decimal import Decimal

from bson import Binary, Decimal128, Int64, ObjectId, Regex, Timestamp

from app.transformation.bson_types import classify_bson_type, convert_bson_for_mysql, infer_mysql_type
from app.transformation.schema_mapper import build_schema_from_samples
from app.transformation.transformer import DocumentTransformer
from tests.conftest import build_rich_bson_dataset


def test_bson_type_classification_and_conversion():
    oid = ObjectId("65f0a1b2c3d4e5f6a7b8c901")
    assert classify_bson_type(oid) == "ObjectId"
    assert classify_bson_type(Int64(5_000_000_000)) == "Int64"
    assert classify_bson_type(Decimal128(Decimal("99.95"))) == "Decimal128"
    assert classify_bson_type(Binary(b"abc")) == "Binary"
    assert classify_bson_type(Timestamp(1700000000, 1)) == "Timestamp"
    assert classify_bson_type(Regex("^a", "i")) == "Regex"

    assert infer_mysql_type({"ObjectId"}, is_source_id=True) == "CHAR(24)"
    assert infer_mysql_type({"Int32", "Int64"}) == "BIGINT"
    assert infer_mysql_type({"Decimal128"}) == "DECIMAL(38,10)"
    assert infer_mysql_type({"Date"}) == "DATETIME(3)"
    assert infer_mysql_type({"Binary"}) == "LONGBLOB"

    dt_val, warns = convert_bson_for_mysql(datetime(2026, 3, 1, 12, 5, 6, 789000, tzinfo=timezone.utc), "DATETIME(3)")
    assert dt_val == "2026-03-01 12:05:06.789"
    assert not warns

    dec_val, _ = convert_bson_for_mysql(Decimal128(Decimal("12345.6789")), "DECIMAL(38,10)")
    assert dec_val == Decimal("12345.6789")

    nan_val, nan_warns = convert_bson_for_mysql(math.nan, "DOUBLE")
    assert nan_val is None
    assert len(nan_warns) == 1

    bin_val, _ = convert_bson_for_mysql(Binary(b"\xde\xad\xbe\xef"), "LONGBLOB")
    assert bin_val == b"\xde\xad\xbe\xef"


def test_flatten_and_child_array_transformation():
    _, _, dataset = build_rich_bson_dataset()
    samples = [
        {
            "database_name": "shop",
            "collection_name": "customers",
            "document_count": len(dataset["customers"]),
            "documents": dataset["customers"],
        }
    ]
    tables, rels, _ = build_schema_from_samples(
        samples,
        mapping_strategy="relational",
        nested_object_strategy="flatten",
        preserve_object_ids=True,
        handle_arrays="child_table",
    )
    tmap = {t.table_name: t for t in tables}
    assert "customers" in tmap
    assert "customers_orders" in tmap
    assert "customers_tags" in tmap
    col_names = {c.name for c in tmap["customers"].columns}
    assert "address_city" in col_names
    assert "address_country" in col_names

    tx = DocumentTransformer(tables, include_original_json=True)
    res = tx.transform_batch("shop", "customers", dataset["customers"])
    assert res.transformed_docs == 3
    assert len(res.failed_records) == 0
    assert len(res.table_rows["customers"]) == 3
    assert len(res.table_rows["customers_orders"]) == 3  # 2 + 1 + 0
    assert len(res.table_rows["customers_tags"]) == 3    # 2 + 1 + 0
    assert len(res.original_json_lines) == 3

    first_row = res.table_rows["customers"][0]
    assert first_row["id"] == "65f0a1b2c3d4e5f6a7b8c901"
    assert first_row["address_city"] == "Lagos"


def test_separate_table_for_nested_documents():
    _, _, dataset = build_rich_bson_dataset()
    samples = [
        {
            "database_name": "shop",
            "collection_name": "customers",
            "document_count": len(dataset["customers"]),
            "documents": dataset["customers"],
        }
    ]
    tables, rels, _ = build_schema_from_samples(
        samples,
        mapping_strategy="relational",
        nested_object_strategy="separate_table",
        handle_arrays="json",
    )
    tmap = {t.table_name: t for t in tables}
    assert "customers_address" in tmap
    assert any(r.from_table == "customers_address" and r.to_table == "customers" for r in rels)

    tx = DocumentTransformer(tables, include_original_json=False)
    res = tx.transform_batch("shop", "customers", dataset["customers"])
    assert len(res.table_rows["customers_address"]) == 3
    assert res.table_rows["customers_address"][0]["city"] == "Lagos"
    # Arrays stored as valid JSON string
    parsed_orders = json.loads(res.table_rows["customers"][0]["orders"])
    assert len(parsed_orders) == 2


def test_failed_conversion_is_recorded_never_silently_skipped():
    bad_doc = {"_id": ObjectId(), "age": "not-an-integer"}
    good_doc = {"_id": ObjectId(), "age": 42}
    samples = [{"database_name": "shop", "collection_name": "users", "document_count": 2, "documents": [good_doc]}]
    tables, _, _ = build_schema_from_samples(samples)
    tx = DocumentTransformer(tables)
    res = tx.transform_batch("shop", "users", [good_doc, bad_doc])
    assert res.transformed_docs == 1
    assert len(res.failed_records) == 1
    assert res.failed_records[0].document_id == str(bad_doc["_id"])
