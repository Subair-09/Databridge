from __future__ import annotations

import json
import logging
from collections import defaultdict
from queue import Empty, Queue
from threading import Lock
from typing import Any, Optional

import redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ProgressBroker:
    """Publishes and subscribes to live migration progress events via Redis with local fallback."""

    def __init__(self) -> None:
        self._local_channels: dict[str, list[Queue]] = defaultdict(list)
        self._local_latest: dict[str, dict[str, Any]] = {}
        self._local_locks: set[str] = set()
        self._ephemeral_secrets: dict[str, str] = {}
        self._lock = Lock()
        self._redis: Optional[redis.Redis] = None
        self._redis_checked = False

    def _get_redis(self) -> Optional[redis.Redis]:
        if self._redis is not None:
            return self._redis
        settings = get_settings()
        if settings.use_local_background_runner:
            return None
        try:
            client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=2.0,
            )
            client.ping()
            self._redis = client
            return client
        except Exception:
            return None

    def check_health(self) -> dict[str, Any]:
        settings = get_settings()
        if settings.use_local_background_runner:
            return {
                "status": "healthy",
                "mode": "local_in_memory",
            }
        try:
            client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
            client.ping()
            info = client.info(section="server")
            return {
                "status": "healthy",
                "mode": "redis",
                "version": info.get("redis_version", "unknown"),
            }
        except Exception as exc:
            return {
                "status": "unhealthy",
                "mode": "redis",
                "detail": str(exc),
            }

    # --- Ephemeral encrypted URI storage (auto-expiring, cleared on job completion) ---
    def store_ephemeral_secret(self, migration_id: str, encrypted_uri: str, ttl_seconds: int = 7200) -> None:
        r = self._get_redis()
        key = f"databridge:ephemeral_uri:{migration_id}"
        if r is not None:
            try:
                r.setex(key, ttl_seconds, encrypted_uri)
                return
            except Exception:
                pass
        with self._lock:
            self._ephemeral_secrets[migration_id] = encrypted_uri

    def get_ephemeral_secret(self, migration_id: str) -> Optional[str]:
        r = self._get_redis()
        key = f"databridge:ephemeral_uri:{migration_id}"
        if r is not None:
            try:
                val = r.get(key)
                if val:
                    return val
            except Exception:
                pass
        with self._lock:
            return self._ephemeral_secrets.get(migration_id)

    def clear_ephemeral_secret(self, migration_id: str) -> None:
        r = self._get_redis()
        key = f"databridge:ephemeral_uri:{migration_id}"
        if r is not None:
            try:
                r.delete(key)
            except Exception:
                pass
        with self._lock:
            self._ephemeral_secrets.pop(migration_id, None)

    # --- Migration Locking (duplicate execution prevention) ---
    def acquire_migration_lock(self, migration_id: str, ttl_seconds: int = 3600) -> bool:
        r = self._get_redis()
        key = f"databridge:lock:{migration_id}"
        if r is not None:
            try:
                return bool(r.set(key, "1", nx=True, ex=ttl_seconds))
            except Exception:
                pass
        with self._lock:
            if migration_id in self._local_locks:
                return False
            self._local_locks.add(migration_id)
            return True

    def release_migration_lock(self, migration_id: str) -> None:
        r = self._get_redis()
        key = f"databridge:lock:{migration_id}"
        if r is not None:
            try:
                r.delete(key)
            except Exception:
                pass
        with self._lock:
            self._local_locks.discard(migration_id)

    # --- Cancellation Flags ---
    def set_cancel_flag(self, migration_id: str) -> None:
        r = self._get_redis()
        key = f"databridge:cancel:{migration_id}"
        if r is not None:
            try:
                r.setex(key, 3600, "1")
            except Exception:
                pass
        with self._lock:
            self._local_latest[f"cancel:{migration_id}"] = {"cancelled": True}

    def is_cancelled(self, migration_id: str) -> bool:
        r = self._get_redis()
        key = f"databridge:cancel:{migration_id}"
        if r is not None:
            try:
                if r.get(key) == "1":
                    return True
            except Exception:
                pass
        with self._lock:
            return bool(self._local_latest.get(f"cancel:{migration_id}", {}).get("cancelled"))

    def clear_cancel_flag(self, migration_id: str) -> None:
        r = self._get_redis()
        key = f"databridge:cancel:{migration_id}"
        if r is not None:
            try:
                r.delete(key)
            except Exception:
                pass
        with self._lock:
            self._local_latest.pop(f"cancel:{migration_id}", None)

    # --- Live Progress Pub/Sub ---
    def publish_progress(self, migration_id: str, payload: dict[str, Any]) -> None:
        serialized = json.dumps(payload, default=str)
        r = self._get_redis()
        if r is not None:
            try:
                r.setex(f"databridge:progress:latest:{migration_id}", 86400, serialized)
                r.publish(f"databridge:progress:{migration_id}", serialized)
            except Exception:
                pass
        with self._lock:
            self._local_latest[migration_id] = payload
            for q in list(self._local_channels.get(migration_id, [])):
                try:
                    q.put_nowait(payload)
                except Exception:
                    pass

    def get_latest_progress(self, migration_id: str) -> Optional[dict[str, Any]]:
        r = self._get_redis()
        if r is not None:
            try:
                raw = r.get(f"databridge:progress:latest:{migration_id}")
                if raw:
                    return json.loads(raw)
            except Exception:
                pass
        with self._lock:
            return self._local_latest.get(migration_id)

    def subscribe_local(self, migration_id: str) -> Queue:
        q: Queue = Queue(maxsize=200)
        with self._lock:
            self._local_channels[migration_id].append(q)
        return q

    def unsubscribe_local(self, migration_id: str, q: Queue) -> None:
        with self._lock:
            ch = self._local_channels.get(migration_id, [])
            if q in ch:
                ch.remove(q)


progress_broker = ProgressBroker()
