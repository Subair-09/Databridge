from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

MONGO_URI_CRED_PATTERN = re.compile(
    r"(mongodb(?:\+srv)?://)([^:@/\s]+):([^@/\s]+)@",
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Mask MongoDB credentials and bearer tokens from any log or error string."""
    if not text:
        return text
    redacted = MONGO_URI_CRED_PATTERN.sub(r"\1***:***@", text)
    redacted = re.sub(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", r"\1***", redacted, flags=re.IGNORECASE)
    return redacted


class CredentialRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive_text(a) if isinstance(a, str) else a
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_sensitive_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(debug: bool = False) -> None:
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(CredentialRedactionFilter())
    root.handlers = [handler]
