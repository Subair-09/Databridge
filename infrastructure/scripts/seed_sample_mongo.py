"""Seed a comprehensive MongoDB test dataset covering all supported BSON types.

Usage:
    python infrastructure/scripts/seed_sample_mongo.py --uri mongodb://localhost:27017/
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal

from bson import Binary, Decimal128, Int64, ObjectId, Regex, Timestamp
from pymongo import MongoClient


def build_sample_documents() -> dict[str, list[dict]]:
    cust_1 = ObjectId("65f0a1b2c3d4e5f6a7b8c901")
    cust_2 = ObjectId("65f0a1b2c3d4e5f6a7b8c902")
    cust_3 = ObjectId("65f0a1b2c3d4e5f6a7b8c903")

    customers = [
        {
            "_id": cust_1,
            "name": "John O'Connor",
            "email": "john@example.com",
            "age": 34,
            "loyalty_points": Int64(9_223_372_036),
            "account_balance": Decimal128(Decimal("125450.75")),
            "rating": 4.85,
            "is_verified": True,
            "signup_date": datetime(2025, 4, 15, 10, 30, 45, 123000, tzinfo=timezone.utc),
            "notes": None,
            "avatar_bytes": Binary(b"\x89PNG\r\n\x1a\nSAMPLE"),
            "sync_ts": Timestamp(1744713045, 1),
            "address": {"city": "Lagos", "country": "Nigeria", "postal_code": "100001"},
            "orders": [
                {"product": "Laptop Pro", "price": Decimal128(Decimal("500000.00")), "qty": 1},
                {"product": "USB-C Hub", "price": Decimal128(Decimal("25000.50")), "qty": 2},
            ],
            "tags": ["enterprise", "priority"],
        },
        {
            "_id": cust_2,
            "name": "Amina Bello",
            "email": "amina@example.com",
            "age": 29,
            "loyalty_points": Int64(15_400),
            "account_balance": Decimal128(Decimal("8420.00")),
            "rating": 4.95,
            "is_verified": True,
            "signup_date": datetime(2025, 8, 22, 14, 12, 0, tzinfo=timezone.utc),
            "notes": "Line 1\nLine 2 with \\ backslash and \"quotes\"",
            "avatar_bytes": Binary(b"RAWBYTES"),
            "sync_ts": Timestamp(1755871920, 2),
            "address": {"city": "Abuja", "country": "Nigeria", "postal_code": "900001"},
            "orders": [
                {"product": "Ergonomic Chair", "price": Decimal128(Decimal("180000.00")), "qty": 1},
            ],
            "tags": ["retail"],
        },
        {
            "_id": cust_3,
            "name": "Chidi Nwosu",
            "email": "chidi@example.com",
            "age": None,
            "loyalty_points": Int64(0),
            "account_balance": Decimal128(Decimal("0.00")),
            "rating": 3.5,
            "is_verified": False,
            "signup_date": datetime(2026, 1, 5, 8, 0, 0, tzinfo=timezone.utc),
            "notes": "Unicode test: café, naïve, 日本語, 🚀",
            "avatar_bytes": None,
            "sync_ts": None,
            "address": {"city": "Port Harcourt", "country": "Nigeria"},
            "orders": [],
            "tags": [],
        },
    ]

    invoices = [
        {
            "_id": ObjectId("65f0a1b2c3d4e5f6a7b8d101"),
            "customer_id": cust_1,
            "invoice_number": "INV-2026-001",
            "total": Decimal128(Decimal("550001.00")),
            "paid": True,
            "issued_at": datetime(2026, 2, 1, 9, 0, 0, tzinfo=timezone.utc),
            "filter_pattern": Regex(r"^INV-\d+$", "i"),
        },
        {
            "_id": ObjectId("65f0a1b2c3d4e5f6a7b8d102"),
            "customer_id": cust_2,
            "invoice_number": "INV-2026-002",
            "total": Decimal128(Decimal("180000.00")),
            "paid": False,
            "issued_at": datetime(2026, 2, 2, 16, 45, 0, tzinfo=timezone.utc),
            "filter_pattern": None,
        },
    ]

    return {"customers": customers, "invoices": invoices}


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed sample MongoDB database for DataBridge testing.")
    parser.add_argument("--uri", default="mongodb://localhost:27017/")
    parser.add_argument("--db", default="databridge_sample")
    args = parser.parse_args()

    client = MongoClient(args.uri)
    db = client[args.db]
    dataset = build_sample_documents()
    for coll_name, docs in dataset.items():
        db[coll_name].drop()
        db[coll_name].insert_many(docs)
        print(f"Seeded {args.db}.{coll_name} with {len(docs)} documents.")
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
