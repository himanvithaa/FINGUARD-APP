"""News & Explainable Sentiment Intelligence API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.session import get_db
from backend.app.services.news_service import fetch_and_store_live_news, list_news
from backend.app.services.warning_service import sync_early_warning_alerts

router = APIRouter(prefix="/news", tags=["News & Sentiment"])


@router.get("")
def get_news(
    bank_name: str | None = Query(default=None),
    sentiment: str | None = Query(default=None),
    event_category: str | None = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    data = list_news(
        db,
        bank_name=bank_name,
        sentiment=sentiment,
        event_category=event_category,
        limit=limit,
    )
    data["live_enabled"] = settings.news_live_enabled
    data["newsapi_configured"] = bool(settings.newsapi_key)
    data["rss_sources_count"] = len(settings.news_rss_urls)
    return data


@router.post("/refresh")
def refresh_news(db: Session = Depends(get_db)):
    news_res = fetch_and_store_live_news(db)
    alert_res = sync_early_warning_alerts(db)
    return {
        "news_sync": news_res,
        "alerts_sync": alert_res,
    }

