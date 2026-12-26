"""FinGuard FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routes_alerts import router as alerts_router
from backend.app.api.routes_banks import router as banks_router
from backend.app.api.routes_news import router as news_router
from backend.app.api.routes_preferences import router as prefs_router
from backend.app.api.routes_reports import router as reports_router
from backend.app.core.config import get_settings
from backend.app.core.logging_config import configure_logging
from backend.app.database.session import SessionLocal, init_db
from backend.app.services.bank_data_service import get_bank_data_service
from backend.app.services.warning_service import sync_early_warning_alerts

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing FinGuard database, analytics service, and early-warning rules...")
    init_db()
    get_bank_data_service()
    db = SessionLocal()
    try:
        sync_early_warning_alerts(db)
    finally:
        db.close()
    yield
    logger.info("Shutting down FinGuard backend.")


settings = get_settings()

app = FastAPI(
    title="FinGuard — Bank Financial Health Intelligence API",
    version="1.0.0",
    description="REST API for Indian bank health intelligence, FinGuard scoring, ML predictions, alerts, news & reports.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error. Check server logs."})


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.app_name, "environment": settings.app_env}


app.include_router(banks_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(news_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(prefs_router, prefix="/api")

