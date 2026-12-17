from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Callable, Iterator, Optional
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

import dns.resolver
from pymongo import MongoClient, ReadPreference
from pymongo.errors import ConfigurationError, OperationFailure, PyMongoError

from app.core.config import get_settings
from app.core.logging import redact_sensitive_text
from app.mongodb.uri_validator import ParsedMongoUri, validate_mongo_uri

logger = logging.getLogger(__name__)

# Optional factory hook used ONLY by automated tests to inject mongomock
_client_factory_override: Optional[Callable[[str, dict[str, Any]], Any]] = None


def set_mongo_client_factory(factory: Optional[Callable[[str, dict[str, Any]], Any]]) -> None:
    global _client_factory_override
    _client_factory_override = factory


class MongoConnectionError(RuntimeError):
    """Sanitized MongoDB connection error that never leaks credentials."""


def _escape_userinfo_if_needed(uri: str) -> str:
    """Safely RFC-3986 encode unescaped special characters (like '@') in username/password."""
    scheme, remainder = uri.strip().split("://", 1)
    slash_idx = remainder.find("/")
    q_idx = remainder.find("?")
    split_points = [i for i in (slash_idx, q_idx) if i != -1]
    authority_end = min(split_points) if split_points else len(remainder)
    authority = remainder[:authority_end]
    tail = remainder[authority_end:]

    if "@" not in authority:
        return uri.strip()

    userinfo, host_part = authority.rsplit("@", 1)
    if ":" not in userinfo:
        safe_user = quote(userinfo, safe="%-._~")
        return f"{scheme}://{safe_user}@{host_part}{tail}"

    raw_user, raw_pass = userinfo.split(":", 1)
    safe_user = quote(raw_user, safe="%-._~")
    safe_pass = quote(raw_pass, safe="%-._~")
    return f"{scheme}://{safe_user}:{safe_pass}@{host_part}{tail}"


def _resolve_srv_via_public_dns(srv_uri: str, timeout_seconds: float = 5.0) -> str:
    """Resolve mongodb+srv:// SRV & TXT records via public DNS (8.8.8.8, 1.1.1.1) when local router DNS fails."""
    _, remainder = srv_uri.split("://", 1)
    slash_idx = remainder.find("/")
    q_idx = remainder.find("?")
    split_points = [i for i in (slash_idx, q_idx) if i != -1]
    authority_end = min(split_points) if split_points else len(remainder)
    authority = remainder[:authority_end]
    tail = remainder[authority_end:]

    if "@" in authority:
        userinfo, srv_host = authority.rsplit("@", 1)
        userinfo_prefix = f"{userinfo}@"
    else:
        srv_host = authority
        userinfo_prefix = ""

    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = ["8.8.8.8", "1.1.1.1"]
    resolver.lifetime = timeout_seconds

    srv_records = resolver.resolve(f"_mongodb._tcp.{srv_host}", "SRV")
    hosts = sorted(f"{str(rec.target).rstrip('.')}:{rec.port}" for rec in srv_records)
    if not hosts:
        raise ConfigurationError(f"No SRV records found for {srv_host}")

    txt_params: list[tuple[str, str]] = []
    try:
        txt_records = resolver.resolve(srv_host, "TXT")
        raw_txt = "".join(
            part.decode("utf-8") if isinstance(part, bytes) else str(part)
            for rec in txt_records
            for part in rec.strings
        )
        if raw_txt:
            txt_params = parse_qsl(raw_txt, keep_blank_values=True)
    except Exception:
        # TXT options are optional in MongoDB SRV spec
        pass

    parsed_tail = urlsplit("http://placeholder" + (tail if tail.startswith("/") else "/" + tail))
    path = parsed_tail.path or "/"
    user_params = parse_qsl(parsed_tail.query, keep_blank_values=True)

    # Merge: TXT defaults + tls=true (required by mongodb+srv spec) + explicit user params taking precedence
    merged: dict[str, str] = {"tls": "true"}
    for k, v in txt_params:
        merged[k] = v
    for k, v in user_params:
        merged[k] = v

    query_str = urlencode(merged)
    return f"mongodb://{userinfo_prefix}{','.join(hosts)}{path}?{query_str}"


def _system_dns_can_resolve_srv(srv_host: str, timeout_seconds: float = 2.0) -> bool:
    """Quickly check whether local system DNS can answer SRV queries before PyMongo blocks."""
    try:
        resolver = dns.resolver.Resolver()
        resolver.lifetime = timeout_seconds
        resolver.resolve(f"_mongodb._tcp.{srv_host}", "SRV")
        return True
    except dns.resolver.NXDOMAIN:
        # Authoritative NXDOMAIN — let public DNS check or surface cleanly
        return False
    except Exception:
        return False


class ReadOnlyMongoClient:
    """Strictly read-only wrapper around PyMongo.

    NEVER exposes write, insert, update, delete, drop, or administrative mutation methods.
    """

    def __init__(self, uri: str) -> None:
        self.parsed: ParsedMongoUri = validate_mongo_uri(uri)
        safe_uri = _escape_userinfo_if_needed(uri)
        settings = get_settings()
        client_kwargs: dict[str, Any] = {
            "connectTimeoutMS": settings.mongo_connect_timeout_ms,
            "socketTimeoutMS": settings.mongo_socket_timeout_ms,
            "serverSelectionTimeoutMS": settings.mongo_server_selection_timeout_ms,
            "readPreference": "secondaryPreferred",
            "appname": "DataBridge-ReadOnly",
            "retryReads": True,
        }
        try:
            if _client_factory_override is not None:
                self._client = _client_factory_override(safe_uri, client_kwargs)
            else:
                target_uri = safe_uri
                if self.parsed.is_srv and not _system_dns_can_resolve_srv(self.parsed.masked_host):
                    logger.warning(
                        "System DNS SRV lookup failed or timed out for %s; resolving SRV via public DNS (8.8.8.8 / 1.1.1.1).",
                        self.parsed.masked_host,
                    )
                    try:
                        target_uri = _resolve_srv_via_public_dns(safe_uri)
                    except Exception as fallback_exc:
                        raise MongoConnectionError(
                            f"MongoDB DNS resolution failed for {self.parsed.masked_host}: "
                            f"{redact_sensitive_text(str(fallback_exc))}"
                        ) from None
                self._client = MongoClient(target_uri, **client_kwargs)
        except MongoConnectionError:
            raise
        except ConfigurationError as exc:
            raise MongoConnectionError(
                f"MongoDB configuration error: {redact_sensitive_text(str(exc))}"
            ) from None
        except Exception as exc:
            raise MongoConnectionError(
                f"Failed to initialize MongoDB client: {redact_sensitive_text(str(exc))}"
            ) from None

    @property
    def raw_client(self) -> Any:
        return self._client

    def ping(self) -> dict[str, Any]:
        try:
            return self._client.admin.command("ping")
        except OperationFailure as exc:
            if self.parsed.default_database:
                try:
                    return self._client[self.parsed.default_database].command("ping")
                except Exception:
                    pass
            raise MongoConnectionError(
                f"Authentication or permission error while connecting to MongoDB: "
                f"{redact_sensitive_text(str(exc))}"
            ) from None
        except PyMongoError as exc:
            raise MongoConnectionError(
                f"Unable to reach MongoDB server ({self.parsed.masked_host}): "
                f"{redact_sensitive_text(str(exc))}"
            ) from None

    def get_server_metadata(self) -> dict[str, Any]:
        version = None
        deployment = "standalone"
        snapshot_supported = False
        try:
            info = self._client.server_info()
            version = info.get("version")
        except Exception:
            pass

        try:
            hello = self._client.admin.command("hello")
            if hello.get("msg") == "isdbgrid":
                deployment = "sharded"
                snapshot_supported = True
            elif hello.get("setName"):
                deployment = f"replica_set ({hello.get('setName')})"
                snapshot_supported = True
        except Exception:
            try:
                is_master = self._client.admin.command("isMaster")
                if is_master.get("setName"):
                    deployment = f"replica_set ({is_master.get('setName')})"
                    snapshot_supported = True
            except Exception:
                pass

        return {
            "server_version": version,
            "deployment_type": deployment,
            "snapshot_supported": snapshot_supported,
        }

    def get_database(self, db_name: str) -> Any:
        return self._client.get_database(
            db_name,
            read_preference=ReadPreference.SECONDARY_PREFERRED,
        )

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass


@contextmanager
def open_readonly_mongo(uri: str) -> Iterator[ReadOnlyMongoClient]:
    client = ReadOnlyMongoClient(uri)
    try:
        yield client
    finally:
        client.close()
