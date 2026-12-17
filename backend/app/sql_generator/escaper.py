from __future__ import annotations

import math
from decimal import Decimal
from typing import Any

_MYSQL_ESCAPE_MAP = {
    "\x00": "\\0",
    "\n": "\\n",
    "\r": "\\r",
    "\\": "\\\\",
    "'": "\\'",
    '"': '\\"',
    "\x1a": "\\Z",
}
_ESCAPE_TRANS = str.maketrans(_MYSQL_ESCAPE_MAP)


def quote_identifier(identifier: str) -> str:
    """Safely quote a MySQL table or column identifier with backticks."""
    cleaned = identifier.replace("`", "``")
    return f"`{cleaned}`"


def escape_sql_string(value: str) -> str:
    """Escape a Python string into a safe MySQL single-quoted string literal."""
    return "'" + value.translate(_ESCAPE_TRANS) + "'"


def format_sql_value(value: Any) -> str:
    """Serialize a typed Python value into a safe, valid MySQL literal."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, Decimal):
        if value.is_nan() or value.is_infinite():
            return "NULL"
        return format(value, "f")
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return "NULL"
        return repr(value)
    if isinstance(value, (bytes, bytearray)):
        if len(value) == 0:
            return "X''"
        return f"X'{value.hex()}'"
    return escape_sql_string(str(value))
