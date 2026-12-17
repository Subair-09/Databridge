from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.bootstrap_admin import ensure_initial_admin_from_env
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.exceptions import DataBridgeError
from app.core.logging import configure_logging, redact_sensitive_text
import app.models  # noqa: F401

settings = get_settings()
configure_logging(debug=settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure storage directories exist
    _ = settings.export_dir_path
    _ = settings.temp_dir_path

    # In SQLite local dev/test mode, create tables automatically if migrations haven't been run
    if settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)

    # Optionally bootstrap first admin ONLY if env vars are explicitly configured and DB has 0 admins
    db = SessionLocal()
    try:
        ensure_initial_admin_from_env(db)
    except Exception as exc:
        logger.warning("Skipping initial admin bootstrap: %s", redact_sensitive_text(str(exc)))
    finally:
        db.close()

    logger.info("DataBridge API v%s started (%s)", settings.app_version, settings.app_env)
    yield
    logger.info("DataBridge API shutting down")


app = FastAPI(
    title="DataBridge API",
    description="MongoDB to MySQL Migration Platform — Extract. Transform. Migrate.",
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/api/docs" if settings.app_env != "production" else None,
    redoc_url="/api/redoc" if settings.app_env != "production" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    expose_headers=["Content-Disposition", "X-Content-SHA256"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(DataBridgeError)
async def databridge_error_handler(_request: Request, exc: DataBridgeError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error_code": exc.error_code, "detail": redact_sensitive_text(exc.message)},
    )


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled exception: %s", redact_sensitive_text(str(exc)))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred. Check server logs for diagnostics."},
    )


app.include_router(api_router, prefix=settings.api_prefix)
