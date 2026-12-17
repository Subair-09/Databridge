from __future__ import annotations

import base64
import json
import math
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from bson import Binary, Code, Decimal128, Int64, MaxKey, MinKey, ObjectId, Regex, Timestamp
from bson import json_util

INT32_MIN = -2_147_483_648
INT32_MAX = 2_147_483_647


def classify_bson_type(value: Any) -> str:
    """Return the canonical DataBridge BSON type label for a Python/PyMongo value."""
    if value is None:
        return "Null"
    if isinstance(value, bool):
        return "Boolean"
    if isinstance(value, ObjectId):
        return "ObjectId"
    if isinstance(value, Decimal128) or isinstance(value, Decimal):
        return "Decimal128"
    if isinstance(value, Int64):
        return "Int64"
    if isinstance(value, int):
        if INT32_MIN <= value <= INT32_MAX:
            return "Int32"
        return "Int64"
    if isinstance(value, float):
        return "Double"
    if isinstance(value, datetime):
        return "Date"
    if isinstance(value, Timestamp):
        return "Timestamp"
    if isinstance(value, (bytes, bytearray, Binary)):
        return "Binary"
    if isinstance(value, uuid.UUID):
        return "UUID"
    if isinstance(value, Regex):
        return "Regex"
    if isinstance(value, Code):
        return "Code"
    if isinstance(value, (MinKey, MaxKey)):
        return "SpecialKey"
    if isinstance(value, dict):
        return "NestedDocument"
    if isinstance(value, list):
        return "Array"
    if isinstance(value, str):
        return "String"
    return "Other"


def infer_mysql_type(
    bson_types: set[str],
    *,
    max_string_len: int = 0,
    date_conversion: str = "utc_datetime3",
    is_source_id: bool = False,
) -> str:
    """Resolve observed BSON types for a column into an optimal MySQL 8/5.7+ data type."""
    non_null = {t for t in bson_types if t != "Null"}

    if is_source_id:
        if non_null == {"ObjectId"}:
            return "CHAR(24)"
        if non_null <= {"Int32", "Int64"}:
            return "BIGINT"
        return "VARCHAR(128)"

    if not non_null:
        return "VARCHAR(255)"

    if non_null == {"ObjectId"}:
        return "CHAR(24)"

    if non_null == {"UUID"}:
        return "CHAR(36)"

    if non_null == {"Boolean"}:
        return "BOOLEAN"

    if non_null == {"Int32"}:
        return "INT"

    if non_null <= {"Int32", "Int64"}:
        return "BIGINT"

    if non_null == {"Decimal128"} or (non_null <= {"Int32", "Int64", "Decimal128"}):
        return "DECIMAL(38,10)"

    if non_null <= {"Int32", "Int64", "Double"}:
        return "DOUBLE"

    if non_null <= {"Int32", "Int64", "Double", "Decimal128"}:
        return "DECIMAL(38,10)"

    if non_null == {"Date"}:
        if date_conversion == "iso8601_varchar":
            return "VARCHAR(35)"
        if date_conversion == "unix_bigint":
            return "BIGINT"
        return "DATETIME(3)"

    if non_null == {"Timestamp"}:
        if date_conversion == "unix_bigint":
            return "BIGINT"
        return "DATETIME(3)"

    if non_null == {"Binary"}:
        return "LONGBLOB"

    if non_null <= {"NestedDocument", "Array"} or "NestedDocument" in non_null or "Array" in non_null:
        return "JSON"

    if non_null == {"Regex"} or non_null == {"Code"} or non_null == {"SpecialKey"}:
        return "JSON"

    if non_null == {"String"}:
        if max_string_len <= 191:
            return "VARCHAR(255)"
        if max_string_len <= 1000:
            return "VARCHAR(1024)"
        if max_string_len <= 60000:
            return "TEXT"
        return "LONGTEXT"

    # Mixed scalar types (e.g., String + Int32 + Date): preserve losslessly as TEXT/VARCHAR
    if max_string_len > 1000:
        return "TEXT"
    return "VARCHAR(512)"


def bson_value_to_jsonable(value: Any) -> Any:
    """Convert any BSON value cleanly into JSON-serializable structures without dropping data."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return str(value)
        return value
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, Decimal128):
        return str(value.to_decimal())
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    if isinstance(value, Timestamp):
        return {
            "$timestamp": {
                "t": value.time,
                "i": value.inc,
                "iso": datetime.fromtimestamp(value.time, tz=timezone.utc).isoformat(),
            }
        }
    if isinstance(value, Binary):
        return {
            "$binary": {
                "base64": base64.b64encode(bytes(value)).decode("ascii"),
                "subType": f"{value.subtype:02x}",
            }
        }
    if isinstance(value, (bytes, bytearray)):
        return {"$binary": {"base64": base64.b64encode(bytes(value)).decode("ascii"), "subType": "00"}}
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Regex):
        return {"$regex": value.pattern, "$options": value.flags}
    if isinstance(value, Code):
        return {"$code": str(value), "$scope": bson_value_to_jsonable(value.scope)}
    if isinstance(value, MinKey):
        return {"$minKey": 1}
    if isinstance(value, MaxKey):
        return {"$maxKey": 1}
    if isinstance(value, dict):
        return {str(k): bson_value_to_jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [bson_value_to_jsonable(v) for v in value]
    return str(value)


def document_to_extended_json(doc: dict[str, Any]) -> str:
    """Serialize a full BSON document into MongoDB Canonical/Relaxed Extended JSON."""
    return json_util.dumps(doc, ensure_ascii=False)


def convert_bson_for_mysql(
    value: Any,
    mysql_type: str,
    *,
    null_handling: str = "preserve_null",
    date_conversion: str = "utc_datetime3",
) -> tuple[Any, list[str]]:
    """Convert a BSON value into a Python value matching the target MySQL column type.

    Returns (converted_value, warnings). Raises ValueError if a value cannot be safely converted.
    """
    warnings: list[str] = []
    upper_type = mysql_type.upper()

    if value is None:
        if null_handling == "empty_string" and any(t in upper_type for t in ("CHAR", "TEXT")):
            return "", warnings
        if null_handling == "default_zero" and any(
            t in upper_type for t in ("INT", "DECIMAL", "DOUBLE", "FLOAT", "BOOL")
        ):
            return 0, warnings
        return None, warnings

    if upper_type == "JSON":
        return json.dumps(bson_value_to_jsonable(value), ensure_ascii=False), warnings

    if "BLOB" in upper_type or "BINARY" in upper_type:
        if isinstance(value, Binary):
            return bytes(value), warnings
        if isinstance(value, (bytes, bytearray)):
            return bytes(value), warnings
        if isinstance(value, str):
            return value.encode("utf-8"), warnings
        return json.dumps(bson_value_to_jsonable(value), ensure_ascii=False).encode("utf-8"), warnings

    if upper_type in ("BOOLEAN", "TINYINT(1)"):
        if isinstance(value, bool):
            return 1 if value else 0, warnings
        if isinstance(value, (int, float)):
            return 1 if value != 0 else 0, warnings
        if isinstance(value, str):
            low = value.strip().lower()
            if low in ("true", "1", "yes", "t"):
                return 1, warnings
            if low in ("false", "0", "no", "f"):
                return 0, warnings
        raise ValueError(f"Cannot convert value of type {type(value).__name__} to BOOLEAN")

    if upper_type in ("INT", "BIGINT", "INTEGER", "SMALLINT"):
        if isinstance(value, bool):
            return int(value), warnings
        if isinstance(value, (int, Int64)):
            return int(value), warnings
        if isinstance(value, Decimal128):
            dec = value.to_decimal()
            if dec == dec.to_integral_value():
                return int(dec), warnings
            raise ValueError(f"Non-integral Decimal128 '{dec}' cannot fit in {upper_type}")
        if isinstance(value, float):
            if math.isnan(value) or math.isinf(value):
                warnings.append(f"Non-finite float '{value}' coerced to NULL for {upper_type}")
                return None, warnings
            if value.is_integer():
                return int(value), warnings
            raise ValueError(f"Fractional float '{value}' cannot fit in {upper_type}")
        if isinstance(value, datetime) and date_conversion == "unix_bigint":
            dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
            return int(dt.timestamp() * 1000), warnings
        if isinstance(value, Timestamp) and date_conversion == "unix_bigint":
            return int(value.time), warnings
        if isinstance(value, str):
            return int(value.strip()), warnings
        raise ValueError(f"Cannot convert {type(value).__name__} to {upper_type}")

    if upper_type.startswith("DECIMAL"):
        if isinstance(value, Decimal128):
            dec = value.to_decimal()
            if dec.is_nan() or dec.is_infinite():
                warnings.append(f"Non-finite Decimal128 '{dec}' coerced to NULL")
                return None, warnings
            return dec, warnings
        if isinstance(value, Decimal):
            if value.is_nan() or value.is_infinite():
                warnings.append(f"Non-finite Decimal '{value}' coerced to NULL")
                return None, warnings
            return value, warnings
        if isinstance(value, bool):
            return Decimal(1 if value else 0), warnings
        if isinstance(value, (int, Int64)):
            return Decimal(int(value)), warnings
        if isinstance(value, float):
            if math.isnan(value) or math.isinf(value):
                warnings.append(f"Non-finite float '{value}' coerced to NULL")
                return None, warnings
            return Decimal(str(value)), warnings
        if isinstance(value, str):
            try:
                return Decimal(value.strip()), warnings
            except InvalidOperation as exc:
                raise ValueError(f"Invalid decimal string '{value}'") from exc
        raise ValueError(f"Cannot convert {type(value).__name__} to {upper_type}")

    if upper_type in ("DOUBLE", "FLOAT"):
        if isinstance(value, bool):
            return float(int(value)), warnings
        if isinstance(value, (int, Int64, float)):
            fval = float(value)
            if math.isnan(fval) or math.isinf(fval):
                warnings.append(f"Non-finite float '{fval}' coerced to NULL for {upper_type}")
                return None, warnings
            return fval, warnings
        if isinstance(value, Decimal128):
            return float(value.to_decimal()), warnings
        if isinstance(value, str):
            return float(value.strip()), warnings
        raise ValueError(f"Cannot convert {type(value).__name__} to {upper_type}")

    if upper_type.startswith("DATETIME") or upper_type == "TIMESTAMP":
        if isinstance(value, datetime):
            dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
            dt_utc = dt.astimezone(timezone.utc)
            # MySQL DATETIME supports 1000-01-01 to 9999-12-31
            if dt_utc.year < 1000 or dt_utc.year > 9999:
                raise ValueError(f"Date year {dt_utc.year} outside MySQL DATETIME range (1000-9999)")
            return dt_utc.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], warnings
        if isinstance(value, Timestamp):
            dt_utc = datetime.fromtimestamp(value.time, tz=timezone.utc)
            if value.inc:
                warnings.append(
                    f"BSON Timestamp ordinal increment ({value.inc}) cannot be stored in {upper_type}; "
                    f"preserved in original_documents.json if enabled."
                )
            return dt_utc.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], warnings
        if isinstance(value, str):
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            dt_utc = dt.astimezone(timezone.utc) if dt.tzinfo else dt
            return dt_utc.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], warnings
        raise ValueError(f"Cannot convert {type(value).__name__} to {upper_type}")

    # Default: CHAR / VARCHAR / TEXT
    if isinstance(value, ObjectId):
        return str(value), warnings
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(), warnings
    if isinstance(value, Decimal128):
        return str(value.to_decimal()), warnings
    if isinstance(value, (dict, list, Regex, Code, Timestamp, Binary, MinKey, MaxKey)):
        return json.dumps(bson_value_to_jsonable(value), ensure_ascii=False), warnings
    if isinstance(value, uuid.UUID):
        return str(value), warnings
    if isinstance(value, bool):
        return "true" if value else "false", warnings
    return str(value), warnings
