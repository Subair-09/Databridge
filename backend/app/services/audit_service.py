from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.logging import redact_sensitive_text
from app.models.audit_log import AuditLog


def _sanitize_metadata(data: Any) -> Any:
    if isinstance(data, str):
        return redact_sensitive_text(data)
    if isinstance(data, dict):
        sanitized = {}
        for k, v in data.items():
            lower_k = str(k).lower()
            if any(secret in lower_k for secret in ("password", "secret", "token", "uri", "credential")):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = _sanitize_metadata(v)
        return sanitized
    if isinstance(data, list):
        return [_sanitize_metadata(i) for i in data]
    return data


def record_audit_log(
    db: Session,
    *,
    user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
    commit: bool = True,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        metadata_json=_sanitize_metadata(metadata or {}),
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
