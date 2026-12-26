from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.app.api.analytics import router as analytics_router
from backend.app.api.auth import router as auth_router
from backend.app.api.companies import router as companies_router
from backend.app.api.models_api import explainability_router, models_router, predictions_router
from backend.app.api.reports import router as reports_router
from backend.app.api.retention import router as retention_router
from backend.app.api.upload import router as upload_router
from backend.app.api.users import router as users_router
from backend.app.core.config import get_settings
from backend.app.core.logging_config import logger
from backend.app.database import engine

settings = get_settings()

app = FastAPI(
    title="SmartChurn API",
    description="SaaS Customer Churn & Retention Analytics Backend",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "Unhandled API exception",
            extra={"request_id": request_id, "method": request.method, "path": request.url.path},
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        f"HTTP {request.method} {request.url.path} -> {response.status_code} ({elapsed_ms}ms)",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
        },
    )
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(companies_router)
app.include_router(upload_router)
app.include_router(models_router)
app.include_router(predictions_router)
app.include_router(explainability_router)
app.include_router(retention_router)
app.include_router(reports_router)
app.include_router(analytics_router)


@app.get("/")
def home() -> dict[str, str]:
    return {"message": "SmartChurn API is running"}


@app.get("/health")
def health_check() -> JSONResponse:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return JSONResponse(status_code=200, content={"status": "healthy", "database": "connected"})
    except Exception:
        logger.error("Health check database connection failed")
        return JSONResponse(status_code=503, content={"status": "unhealthy", "database": "disconnected"})
