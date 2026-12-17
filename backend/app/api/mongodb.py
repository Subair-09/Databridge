from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.database import get_db
from app.models.admin_user import AdminUser
from app.mongodb.client import MongoConnectionError
from app.mongodb.discovery import discover_collections, discover_databases, test_mongo_connection
from app.mongodb.inspector import inspect_mongodb_schema
from app.mongodb.uri_validator import MongoUriValidationError
from app.schemas.mongodb import (
    CollectionInfo,
    DatabaseInfo,
    DiscoverCollectionsRequest,
    InspectSchemaRequest,
    InspectSchemaResponse,
    MongoUriRequest,
    TestConnectionResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/mongodb", tags=["MongoDB Source"])


@router.post("/test-connection", response_model=TestConnectionResponse)
def api_test_connection(
    payload: MongoUriRequest,
    request: Request,
    user: AdminUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = test_mongo_connection(payload.uri)
    except MongoUriValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except MongoConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    record_audit_log(
        db,
        user_id=user.id,
        action="mongodb.connection_tested",
        resource_type="mongodb_source",
        resource_id=result.masked_host,
        ip_address=get_client_ip(request),
        metadata={"database_count": result.database_count, "deployment": result.deployment_type},
    )
    return result


@router.post("/discover-databases", response_model=list[DatabaseInfo])
def api_discover_databases(
    payload: MongoUriRequest,
    user: AdminUser = Depends(get_current_user),
):
    try:
        return discover_databases(payload.uri)
    except MongoUriValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except MongoConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.post("/discover-collections", response_model=list[CollectionInfo])
def api_discover_collections(
    payload: DiscoverCollectionsRequest,
    user: AdminUser = Depends(get_current_user),
):
    try:
        return discover_collections(payload.uri, payload.database_names)
    except MongoUriValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except MongoConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.post("/inspect-schema", response_model=InspectSchemaResponse)
def api_inspect_schema(
    payload: InspectSchemaRequest,
    user: AdminUser = Depends(get_current_user),
):
    try:
        return inspect_mongodb_schema(payload)
    except MongoUriValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except MongoConnectionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
