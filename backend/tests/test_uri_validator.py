from __future__ import annotations

import pytest

from app.core.logging import redact_sensitive_text
from app.mongodb.uri_validator import MongoUriValidationError, mask_mongo_uri, validate_mongo_uri


def test_valid_standard_and_srv_uris():
    srv = validate_mongo_uri("mongodb+srv://readonly:supersecret@cluster0.example.mongodb.net/shop_db?retryWrites=true")
    assert srv.is_srv is True
    assert srv.masked_host == "cluster0.example.mongodb.net"
    assert srv.default_database == "shop_db"
    assert srv.has_credentials is True

    std = validate_mongo_uri("mongodb://user:pass@127.0.0.1:27017,127.0.0.2:27017/mydb")
    assert std.is_srv is False
    assert std.masked_host == "127.0.0.1:27017 (+1 hosts)"
    assert std.default_database == "mydb"


@pytest.mark.parametrize(
    "bad_uri",
    [
        "",
        "http://localhost:27017/db",
        "mysql://root:pass@localhost:3306/db",
        "mongodb://",
        "mongodb+srv://user:pass@cluster.mongodb.net:27017/db",
        "mongodb+srv://a.mongodb.net,b.mongodb.net/db",
        "mongodb://localhost:99999/db",
        "mongodb://localhost:27017/db\nmalicious",
    ],
)
def test_invalid_uris_rejected(bad_uri: str):
    with pytest.raises(MongoUriValidationError):
        validate_mongo_uri(bad_uri)


def test_credential_redaction_and_masking():
    raw = "Error connecting to mongodb+srv://alice:MyTopSecret99@cluster.mongodb.net/prod with Bearer abc.def.ghi"
    redacted = redact_sensitive_text(raw)
    assert "alice" not in redacted
    assert "MyTopSecret99" not in redacted
    assert "abc.def.ghi" not in redacted
    assert "mongodb+srv://***:***@cluster.mongodb.net/prod" in redacted

    masked = mask_mongo_uri("mongodb://bob:secretpass@10.0.0.5:27017/app")
    assert "secretpass" not in masked
    assert "bob" not in masked
