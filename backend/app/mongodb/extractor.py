from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Optional

from bson import ObjectId
from pymongo.errors import AutoReconnect, NetworkTimeout, PyMongoError

from app.core.logging import redact_sensitive_text
from app.mongodb.client import ReadOnlyMongoClient

logger = logging.getLogger(__name__)


@dataclass
class BatchResult:
    database_name: str
    collection_name: str
    batch_number: int
    documents: list[dict[str, Any]]
    last_id: Optional[Any]


def _deserialize_checkpoint_id(raw_id: Optional[str]) -> Optional[Any]:
    if raw_id is None:
        return None
    if raw_id.startswith("oid:"):
        try:
            return ObjectId(raw_id[4:])
        except Exception:
            return raw_id[4:]
    if raw_id.startswith("int:"):
        try:
            return int(raw_id[4:])
        except Exception:
            return raw_id[4:]
    if raw_id.startswith("str:"):
        return raw_id[4:]
    # Backwards compatibility
    if ObjectId.is_valid(raw_id):
        return ObjectId(raw_id)
    return raw_id


def serialize_checkpoint_id(doc_id: Any) -> str:
    if isinstance(doc_id, ObjectId):
        return f"oid:{str(doc_id)}"
    if isinstance(doc_id, int) and not isinstance(doc_id, bool):
        return f"int:{doc_id}"
    return f"str:{str(doc_id)}"


class MongoBatchExtractor:
    """Cursor-based batched document extractor with deterministic _id checkpointing & retry."""

    def __init__(
        self,
        client: ReadOnlyMongoClient,
        batch_size: int = 1000,
        max_retries: int = 3,
        retry_delay_seconds: float = 1.5,
    ) -> None:
        self.client = client
        self.batch_size = max(1, batch_size)
        self.max_retries = max_retries
        self.retry_delay_seconds = retry_delay_seconds

    def count_collection(self, database_name: str, collection_name: str) -> int:
        coll = self.client.get_database(database_name)[collection_name]
        try:
            return int(coll.count_documents({}))
        except Exception:
            return int(coll.estimated_document_count())

    def extract_batches(
        self,
        database_name: str,
        collection_name: str,
        resume_after_id: Optional[str] = None,
        should_cancel: Optional[Callable[[], bool]] = None,
    ) -> Iterator[BatchResult]:
        """Stream documents in bounded batches without loading the collection into RAM."""
        coll = self.client.get_database(database_name)[collection_name]
        cursor_last_id = _deserialize_checkpoint_id(resume_after_id)
        batch_number = 0
        attempt = 0

        while True:
            if should_cancel and should_cancel():
                return

            query: dict[str, Any] = {}
            if cursor_last_id is not None:
                query = {"_id": {"$gt": cursor_last_id}}

            try:
                cursor = coll.find(query).sort("_id", 1).batch_size(self.batch_size)
                batch: list[dict[str, Any]] = []
                for doc in cursor:
                    if should_cancel and should_cancel():
                        cursor.close()
                        return
                    batch.append(doc)
                    if len(batch) >= self.batch_size:
                        batch_number += 1
                        last_doc_id = batch[-1].get("_id")
                        yield BatchResult(
                            database_name=database_name,
                            collection_name=collection_name,
                            batch_number=batch_number,
                            documents=batch,
                            last_id=last_doc_id,
                        )
                        cursor_last_id = last_doc_id
                        batch = []
                        attempt = 0

                if batch:
                    batch_number += 1
                    last_doc_id = batch[-1].get("_id")
                    yield BatchResult(
                        database_name=database_name,
                        collection_name=collection_name,
                        batch_number=batch_number,
                        documents=batch,
                        last_id=last_doc_id,
                    )
                    cursor_last_id = last_doc_id

                cursor.close()
                return
            except (AutoReconnect, NetworkTimeout) as exc:
                attempt += 1
                logger.warning(
                    "Transient MongoDB read error on %s.%s (attempt %d/%d): %s",
                    database_name,
                    collection_name,
                    attempt,
                    self.max_retries,
                    redact_sensitive_text(str(exc)),
                )
                if attempt > self.max_retries:
                    raise
                time.sleep(self.retry_delay_seconds * attempt)
            except PyMongoError as exc:
                raise RuntimeError(
                    f"MongoDB extraction error on {database_name}.{collection_name}: "
                    f"{redact_sensitive_text(str(exc))}"
                ) from None
