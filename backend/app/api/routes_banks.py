"""Bank analytics, exploration, profile, comparison, rankings, simulation, and ML prediction routes."""

from __future__ import annotations

import logging
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.entities import NewsArticle, Notification
from backend.app.schemas.api_schemas import CompareRequest, SimulationRequest
from backend.app.services.bank_data_service import get_bank_data_service
from backend.ml.explainability import compute_global_feature_importance
from backend.ml.predict import load_model_artifact, predict_bank_next_year
from backend.ml.preprocessing import load_chronological_splits

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Banks & Analytics"])


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    svc = get_bank_data_service()
    stats = svc.get_overview_stats()
    unread_alerts = db.query(Notification).filter(Notification.is_read.is_(False)).count()
    total_alerts = db.query(Notification).count()
    top_alerts = (
        db.query(Notification)
        .filter(Notification.is_read.is_(False))
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(5)
        .all()
    )
    latest_news = (
        db.query(NewsArticle)
        .order_by(NewsArticle.published_at.desc(), NewsArticle.id.desc())
        .limit(5)
        .all()
    )
    return {
        **stats,
        "unread_alerts_count": unread_alerts,
        "active_alerts_count": total_alerts,
        "top_alerts": [
            {
                "id": a.id,
                "bank_name": a.bank_name,
                "severity": a.severity,
                "title": a.title,
                "financial_year": a.financial_year,
                "triggering_indicator": a.triggering_indicator,
            }
            for a in top_alerts
        ],
        "latest_news": [
            {
                "id": n.id,
                "headline": n.headline,
                "source": n.source,
                "published_at": n.published_at,
                "related_bank": n.related_bank,
                "sentiment": n.sentiment,
                "event_category": n.event_category,
                "article_url": n.article_url,
            }
            for n in latest_news
        ],
    }


@router.get("/banks")
def list_banks(
    search: str | None = Query(default=None),
    bank_type: str | None = Query(default=None),
    health_category: str | None = Query(default=None),
    financial_year: str | None = Query(default=None),
    sort_by: str = Query(default="fin_guard_score"),
    sort_order: str = Query(default="desc"),
):
    svc = get_bank_data_service()
    return svc.list_banks(
        search=search,
        bank_type=bank_type,
        health_category=health_category,
        financial_year=financial_year,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/banks/{bank_name}")
def get_bank_profile(bank_name: str):
    decoded = unquote(bank_name)
    svc = get_bank_data_service()
    try:
        return svc.get_bank_profile(decoded)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/simulate")
def simulate_what_if(req: SimulationRequest):
    svc = get_bank_data_service()
    try:
        return svc.run_what_if_simulation(
            bank_name=req.bank_name,
            net_npa_ratio=req.net_npa_ratio,
            car=req.car,
            roa=req.roa,
            cost_to_income=req.cost_to_income,
            financial_year=req.financial_year,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/compare")
def compare_banks(req: CompareRequest):
    svc = get_bank_data_service()
    try:
        return svc.compare_banks(req.bank_names)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/rankings")
def get_rankings(
    financial_year: str | None = Query(default=None),
    bank_type: str = Query(default="Private Sector Bank"),
    sort_by: str = Query(default="FinGuard_Score"),
):
    svc = get_bank_data_service()
    return svc.get_rankings(financial_year=financial_year, bank_type=bank_type, sort_by=sort_by)


@router.get("/predictions/{bank_name}")
def get_prediction(bank_name: str):
    decoded = unquote(bank_name)
    svc = get_bank_data_service()
    if decoded not in svc.get_all_bank_names():
        raise HTTPException(status_code=404, detail=f"Bank '{decoded}' not found.")
    return predict_bank_next_year(decoded, scored_df=svc.scored_df)


@router.get("/ml/overview")
def get_ml_and_validation_overview():
    svc = get_bank_data_service()
    overview = svc.get_validation_and_ml_overview()
    splits = load_chronological_splits()
    art = load_model_artifact()
    overview["global_feature_importance"] = compute_global_feature_importance(
        art, splits["X_test"], splits["y_test"]
    )
    return overview

