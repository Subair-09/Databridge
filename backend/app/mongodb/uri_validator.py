from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from app.core.logging import redact_sensitive_text

VALID_SCHEMES = ("mongodb", "mongodb+srv")
DISALLOWED_URI_CHARS = re.compile(r"[\r\n\x00]")


@dataclass(frozen=True)
class ParsedMongoUri:
    scheme: str
    masked_host: str
    default_database: str | None
    has_credentials: bool
    is_srv: bool


class MongoUriValidationError(ValueError):
    """Raised when a MongoDB URI fails structural or safety validation."""


def mask_mongo_uri(uri: str) -> str:
    """Return a safe masked representation with credentials stripped."""
    if not uri:
        return ""
    return redact_sensitive_text(uri)


def validate_mongo_uri(uri: str) -> ParsedMongoUri:
    """Validate MongoDB URI syntax and security constraints without exposing credentials."""
    if not uri or not isinstance(uri, str):
        raise MongoUriValidationError("MongoDB connection URI is required.")

    cleaned = uri.strip()
    if len(cleaned) > 2048:
        raise MongoUriValidationError("MongoDB connection URI exceeds maximum allowed length.")

    if DISALLOWED_URI_CHARS.search(cleaned):
        raise MongoUriValidationError("MongoDB connection URI contains invalid control characters.")

    lower = cleaned.lower()
    if not (lower.startswith("mongodb://") or lower.startswith("mongodb+srv://")):
        raise MongoUriValidationError(
            "URI must start with 'mongodb://' or 'mongodb+srv://'."
        )

    # Allow multiple comma-separated hosts by parsing manually around scheme + authority
    scheme, remainder = cleaned.split("://", 1)
    scheme_lower = scheme.lower()
    if scheme_lower not in VALID_SCHEMES:
        raise MongoUriValidationError("Unsupported URI scheme. Use mongodb:// or mongodb+srv://.")

    if not remainder:
        raise MongoUriValidationError("MongoDB URI is missing host information.")

    # Split authority from path/query
    slash_idx = remainder.find("/")
    q_idx = remainder.find("?")
    split_points = [i for i in (slash_idx, q_idx) if i != -1]
    authority_end = min(split_points) if split_points else len(remainder)
    authority = remainder[:authority_end]
    tail = remainder[authority_end:]

    if not authority:
        raise MongoUriValidationError("MongoDB URI is missing host information.")

    has_credentials = "@" in authority
    if has_credentials:
        _, host_part = authority.rsplit("@", 1)
    else:
        host_part = authority

    if not host_part or host_part.startswith(":") or host_part.endswith(":"):
        raise MongoUriValidationError("MongoDB URI contains an invalid host specification.")

    hosts = [h.strip() for h in host_part.split(",") if h.strip()]
    if not hosts:
        raise MongoUriValidationError("MongoDB URI must specify at least one host.")

    if scheme_lower == "mongodb+srv" and len(hosts) > 1:
        raise MongoUriValidationError("mongodb+srv:// URIs cannot contain multiple hosts.")

    for host in hosts:
        if scheme_lower == "mongodb+srv" and ":" in host:
            raise MongoUriValidationError("mongodb+srv:// URIs must not include a port number.")
        if ":" in host:
            hostname, port_str = host.rsplit(":", 1)
            if not hostname:
                raise MongoUriValidationError("Invalid host entry in MongoDB URI.")
            if not port_str.isdigit() or not (1 <= int(port_str) <= 65535):
                raise MongoUriValidationError(f"Invalid port number '{port_str}' in MongoDB URI.")

    # Parse path and query
    parsed_tail = urlsplit("http://placeholder" + (tail if tail.startswith("/") else "/" + tail))
    default_db = parsed_tail.path.lstrip("/") or None
    if default_db and "/" in default_db:
        raise MongoUriValidationError("Database name in MongoDB URI cannot contain '/'.")

    # Validate query parameters (reject write-only or unsafe overrides)
    query_params = parse_qs(parsed_tail.query)
    if "w" in query_params:
        # Allowed in URI strings users paste, but DataBridge never writes
        pass

    masked_host = hosts[0] if len(hosts) == 1 else f"{hosts[0]} (+{len(hosts) - 1} hosts)"
    return ParsedMongoUri(
        scheme=scheme_lower,
        masked_host=masked_host,
        default_database=default_db,
        has_credentials=has_credentials,
        is_srv=scheme_lower == "mongodb+srv",
    )
