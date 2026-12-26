"""Early-warning & persistent in-app notification routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.entities import Notification
from backend.app.services.warning_service import list_notifications, sync_early_warning_alerts

router = APIRouter(prefix="/alerts", tags=["Early Warnings & Notifications"])


@router.get("")
def get_alerts(
    severity: str | None = Query(default=None),
    bank_name: str | None = Query(default=None),
    unread_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    return list_notifications(db, severity=severity, bank_name=bank_name, unread_only=unread_only)


@router.post("/sync")
def sync_alerts(db: Session = Depends(get_db)):
    return sync_early_warning_alerts(db)


@router.post("/{alert_id}/read")
def mark_alert_read(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(Notification).filter(Notification.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    alert.is_read = True
    db.commit()
    return {"id": alert.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(db: Session = Depends(get_db)):
    updated = db.query(Notification).filter(Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"marked_read": int(updated)}

