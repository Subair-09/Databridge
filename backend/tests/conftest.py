from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Generator

import mongomock
import pytest
from bson import Binary, Decimal128, Int64, ObjectId, Regex, Timestamp
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Ensure local test settings BEFORE importing app modules
os.environ["APP_ENV"] = "test"
os.environ["USE_LOCAL_BACKGROUND_RUNNER"] = "true"
os.environ["SECRET_KEY"] = "test-only-secret-key-for-databridge-pytest-suite-1234567890"

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.security import hash_password, rate_limiter
from app.main import app
from app.models.admin_user import AdminUser
from app.mongodb.client import set_mongo_client_factory
from app.services import migration_service
from app.workers import runner as worker_runner


def build_rich_bson_dataset() -> tuple[ObjectId, ObjectId, dict[str, list[dict]]]:
    c1 = ObjectId("65f0a1b2c3d4e5f6a7b8c901")
    c2 = ObjectId("65f0a1b2c3d4e5f6a7b8c902")
    c3 = ObjectId("65f0a1b2c3d4e5f6a7b8c903")

    customers = [
        {
            "_id": c1,
            "name": "John O'Connor",
            "email": "john@example.com",
            "age": 34,
            "big_counter": Int64(9_223_372_036),
            "balance": Decimal128(Decimal("125450.75")),
            "score": 4.85,
            "active": True,
            "created_at": datetime(2025, 4, 15, 10, 30, 45, 123000, tzinfo=timezone.utc),
            "notes": "Drop table '; DROP TABLE customers; -- \\ \n line2",
            "raw_bin": Binary(b"\x01\x02\x03\x04PNG"),
            "op_ts": Timestamp(1744713045, 1),
            "address": {"city": "Lagos", "country": "Nigeria"},
            "orders": [
                {"product": "Laptop", "price": 500000},
                {"product": "Mouse", "price": 15000},
            ],
            "tags": ["vip", "enterprise"],
        },
        {
            "_id": c2,
            "name": "Amina Bello",
            "email": "amina@example.com",
            "age": 29,
            "big_counter": Int64(42000),
            "balance": Decimal128(Decimal("8420.50")),
            "score": 4.95,
            "active": True,
            "created_at": datetime(2025, 8, 22, 14, 12, 0, tzinfo=timezone.utc),
            "notes": None,
            "raw_bin": None,
            "op_ts": None,
            "address": {"city": "Abuja", "country": "Nigeria"},
            "orders": [{"product": "Desk", "price": 120000}],
            "tags": ["standard"],
        },
        {
            "_id": c3,
            "name": "Chidi 日本語 🚀",
            "email": "chidi@example.com",
            "age": None,
            "big_counter": Int64(0),
            "balance": Decimal128(Decimal("0.00")),
            "score": 3.5,
            "active": False,
            "created_at": datetime(2026, 1, 5, 8, 0, 0, tzinfo=timezone.utc),
            "notes": "Unicode café",
            "raw_bin": Binary(b""),
            "op_ts": None,
            "address": {"city": "Port Harcourt", "country": "Nigeria"},
            "orders": [],
            "tags": [],
        },
    ]

    invoices = [
        {
            "_id": ObjectId("65f0a1b2c3d4e5f6a7b8d101"),
            "customer_id": c1,
            "invoice_no": "INV-001",
            "amount": Decimal128(Decimal("515000.00")),
            "pattern": Regex(r"^INV-\d+$", "i"),
        },
        {
            "_id": ObjectId("65f0a1b2c3d4e5f6a7b8d102"),
            "customer_id": c2,
            "invoice_no": "INV-002",
            "amount": Decimal128(Decimal("120000.00")),
            "pattern": None,
        },
    ]

    return c1, c2, {"customers": customers, "invoices": invoices}


@pytest.fixture
def mock_mongo_client() -> Generator[mongomock.MongoClient, None, None]:
    client = mongomock.MongoClient()
    _, _, dataset = build_rich_bson_dataset()
    db = client["ecommerce_test"]
    for coll_name, docs in dataset.items():
        db[coll_name].insert_many(docs)

    # Also create a second database
    client["analytics_test"]["events"].insert_many(
        [{"_id": ObjectId(), "event": "login", "count": i} for i in range(1, 6)]
    )

    set_mongo_client_factory(lambda _uri, _kwargs: client)
    try:
        yield client
    finally:
        set_mongo_client_factory(None)


@pytest.fixture
def test_db_and_client(tmp_path: Path, monkeypatch) -> Generator[dict, None, None]:
    db_file = tmp_path / "test_databridge.db"
    export_dir = tmp_path / "exports"
    temp_dir = tmp_path / "tmp"
    export_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("EXPORT_STORAGE_DIR", str(export_dir))
    monkeypatch.setenv("TEMP_WORK_DIR", str(temp_dir))
    monkeypatch.setenv("USE_LOCAL_BACKGROUND_RUNNER", "true")
    get_settings.cache_clear()
    rate_limiter._buckets.clear()

    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, class_=Session)
    Base.metadata.create_all(bind=test_engine)

    # Override FastAPI dependency and worker session factory
    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(worker_runner, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(migration_service, "SessionLocal", TestingSessionLocal)

    # Seed admin and secondary operator users (dynamic test passwords, never hardcoded in prod code)
    db = TestingSessionLocal()
    admin = AdminUser(
        email="admin@databridge.test",
        full_name="Test Admin",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        is_active=True,
    )
    operator = AdminUser(
        email="operator@databridge.test",
        full_name="Test Operator",
        password_hash=hash_password("OperatorPass123!"),
        role="operator",
        is_active=True,
    )
    db.add_all([admin, operator])
    db.commit()
    db.refresh(admin)
    db.refresh(operator)
    db.close()

    with TestClient(app) as client:
        yield {
            "client": client,
            "session_factory": TestingSessionLocal,
            "admin": admin,
            "operator": operator,
            "export_dir": export_dir,
            "tmp_path": tmp_path,
        }

    app.dependency_overrides.clear()
    test_engine.dispose()
    get_settings.cache_clear()
