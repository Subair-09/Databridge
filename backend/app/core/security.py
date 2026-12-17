from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
)


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except Exception:
        return False


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> tuple[str, int]:
    settings = get_settings()
    expire_delta = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(timezone.utc)
    exp = now + expire_delta
    payload = {
        "sub": subject,
        "role": role,
        "type": "access",
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    return token, int(expire_delta.total_seconds())


def create_refresh_token(subject: str, remember_me: bool = False) -> tuple[str, datetime]:
    settings = get_settings()
    days = settings.refresh_token_expire_days * (2 if remember_me else 1)
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=days)
    payload = {
        "sub": subject,
        "type": "refresh",
        "jti": secrets.token_urlsafe(24),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    return token, exp


def create_signed_download_token(export_id: str, user_id: str) -> tuple[str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(seconds=settings.signed_download_ttl_seconds)
    payload = {
        "sub": user_id,
        "export_id": export_id,
        "type": "download",
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    return token, exp


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected token type '{expected_type}'")
    return payload


def encrypt_ephemeral_uri(uri: str) -> str:
    """Encrypt a MongoDB URI strictly for ephemeral in-flight job transit."""
    fernet = Fernet(get_settings().resolved_fernet_key())
    return fernet.encrypt(uri.encode("utf-8")).decode("utf-8")


def decrypt_ephemeral_uri(ciphertext: str, ttl_seconds: Optional[int] = None) -> str:
    fernet = Fernet(get_settings().resolved_fernet_key())
    try:
        raw = fernet.decrypt(ciphertext.encode("utf-8"), ttl=ttl_seconds)
        return raw.decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Ephemeral connection credential has expired or is invalid") from exc


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter with optional Redis acceleration."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check_and_record(self, key: str, max_attempts: int, window_seconds: int) -> tuple[bool, int]:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_attempts:
                retry_after = int(max(1, window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)


rate_limiter = SlidingWindowRateLimiter()
