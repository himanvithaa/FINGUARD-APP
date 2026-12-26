"""PDF & Excel report generation and safe file download routes."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.session import get_db
from backend.app.models.entities import GeneratedReport
from backend.app.schemas.api_schemas import CompareRequest, ReportRequest
from backend.app.services.report_service import generate_bank_report, generate_comparison_excel

router = APIRouter(prefix="/reports", tags=["Reports"])

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.(pdf|xlsx)$")


@router.post("/generate")
def create_report(req: ReportRequest, db: Session = Depends(get_db)):
    try:
        res = generate_bank_report(
            db,
            bank_name=req.bank_name,
            financial_year=req.financial_year,
            historical_period=req.historical_period,
            report_format=req.report_format,
        )
        return {
            **res,
            "download_url": f"/api/reports/download/{res['filename']}",
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/compare")
def create_comparison_report(req: CompareRequest):
    try:
        res = generate_comparison_excel(req.bank_names)
        return {
            **res,
            "download_url": f"/api/reports/download/{res['filename']}",
        }
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("")
def list_generated_reports(db: Session = Depends(get_db)):
    items = db.query(GeneratedReport).order_by(GeneratedReport.created_at.desc()).limit(50).all()
    return {
        "reports": [
            {
                "id": r.id,
                "bank_name": r.bank_name,
                "financial_year": r.financial_year,
                "historical_period": r.historical_period,
                "report_format": r.report_format,
                "filename": r.filename,
                "file_size_bytes": r.file_size_bytes,
                "created_at": r.created_at.isoformat(),
                "download_url": f"/api/reports/download/{r.filename}",
            }
            for r in items
        ]
    }


@router.get("/download/{filename}")
def download_report(filename: str):
    if not SAFE_FILENAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid filename format.")

    settings = get_settings()
    reports_dir = settings.reports_dir.resolve()
    target = (reports_dir / filename).resolve()
    if target.parent != reports_dir or not target.exists():
        raise HTTPException(status_code=404, detail="Requested report file not found.")

    media_type = (
        "application/pdf"
        if filename.lower().endswith(".pdf")
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return FileResponse(path=target, media_type=media_type, filename=filename)

