"""Pydantic request and response schemas for FinGuard API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SimulationRequest(BaseModel):
    bank_name: str = Field(..., min_length=2, max_length=200)
    financial_year: str | None = Field(default=None, max_length=20)
    net_npa_ratio: float = Field(..., ge=-5.0, le=100.0)
    car: float = Field(..., ge=-50.0, le=100.0)
    roa: float = Field(..., ge=-50.0, le=50.0)
    cost_to_income: float = Field(..., ge=0.0, le=500.0)


class CompareRequest(BaseModel):
    bank_names: list[str] = Field(..., min_length=2, max_length=6)


class PreferencesUpdateRequest(BaseModel):
    default_bank_category: str | None = Field(default=None, max_length=64)
    alert_min_severity: str | None = Field(default=None, max_length=32)
    news_live_enabled: bool | None = None
    recently_viewed: list[str] | None = None


class ReportRequest(BaseModel):
    bank_name: str = Field(..., min_length=2, max_length=200)
    financial_year: str | None = Field(default=None, max_length=20)
    historical_period: str = Field(default="all", max_length=64)  # all | last_5 | last_3
    report_format: str = Field(default="pdf", pattern="^(pdf|xlsx)$")

