"""Persistent user preferences, saved/watchlisted banks, and recently viewed banks routes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.entities import SavedBank, UserPreference
from backend.app.schemas.api_schemas import PreferencesUpdateRequest
from backend.app.services.bank_data_service import get_bank_data_service

router = APIRouter(tags=["Settings & Preferences"])


def _get_or_create_pref(db: Session) -> UserPreference:
    pref = db.query(UserPreference).filter(UserPreference.id == 1).first()
    if pref is None:
        pref = UserPreference(id=1)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


@router.get("/preferences")
def get_preferences(db: Session = Depends(get_db)):
    pref = _get_or_create_pref(db)
    try:
        recent = json.loads(pref.recently_viewed_json)
    except Exception:
        recent = []
    saved = [s.bank_name for s in db.query(SavedBank).order_by(SavedBank.created_at.desc()).all()]
    return {
        "default_bank_category": pref.default_bank_category,
        "alert_min_severity": pref.alert_min_severity,
        "news_live_enabled": pref.news_live_enabled,
        "recently_viewed": recent,
        "saved_banks": saved,
        "updated_at": pref.updated_at.isoformat(),
    }


@router.put("/preferences")
def update_preferences(req: PreferencesUpdateRequest, db: Session = Depends(get_db)):
    pref = _get_or_create_pref(db)
    if req.default_bank_category is not None:
        pref.default_bank_category = req.default_bank_category
    if req.alert_min_severity is not None:
        pref.alert_min_severity = req.alert_min_severity
    if req.news_live_enabled is not None:
        pref.news_live_enabled = req.news_live_enabled
    if req.recently_viewed is not None:
        pref.recently_viewed_json = json.dumps(req.recently_viewed[:10])
    pref.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_preferences(db)


@router.post("/recent-banks/{bank_name}")
def record_recent_bank(bank_name: str, db: Session = Depends(get_db)):
    decoded = unquote(bank_name)
    svc = get_bank_data_service()
    if decoded not in svc.get_all_bank_names():
        raise HTTPException(status_code=404, detail="Bank not found.")
    pref = _get_or_create_pref(db)
    try:
        recent = json.loads(pref.recently_viewed_json)
    except Exception:
        recent = []
    recent = [b for b in recent if b != decoded]
    recent.insert(0, decoded)
    pref.recently_viewed_json = json.dumps(recent[:8])
    pref.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"recently_viewed": recent[:8]}


@router.post("/saved-banks/{bank_name}")
def save_bank(bank_name: str, db: Session = Depends(get_db)):
    decoded = unquote(bank_name)
    svc = get_bank_data_service()
    if decoded not in svc.get_all_bank_names():
        raise HTTPException(status_code=404, detail="Bank not found.")
    existing = db.query(SavedBank).filter(SavedBank.bank_name == decoded).first()
    if not existing:
        db.add(SavedBank(bank_name=decoded))
        db.commit()
    return {"saved": True, "bank_name": decoded}


@router.delete("/saved-banks/{bank_name}")
def unsave_bank(bank_name: str, db: Session = Depends(get_db)):
    decoded = unquote(bank_name)
    db.query(SavedBank).filter(SavedBank.bank_name == decoded).delete()
    db.commit()
    return {"saved": False, "bank_name": decoded}

