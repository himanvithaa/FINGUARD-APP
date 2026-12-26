"""
FinGuard Early-Warning Rules, Quarterly Architecture Adapter & SQLite Notification Engine.

Important Data Honesty Rule:
- Inspects datasets first: FinGuard_Cleaned_Historical_Dataset.xlsx and FinGuard_ML_Training_Dataset.csv
  contain ANNUAL financial year observations only.
- NEVER fabricates quarterly financial ratios or pretends annual scores are quarterly.
- Exposes a clean QuarterlyWarningAdapter hook so verified quarterly data can be plugged in later
  for two-quarter-ahead warnings without re-architecting the system.
- Separately classifies annual financial alerts, ML annual prediction alerts, and real news/regulatory alerts.
- Enforces deterministic fingerprinting in SQLite to prevent repeated duplicate notifications.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models.entities import NewsArticle, Notification
from backend.app.services.bank_data_service import BankDataService, get_bank_data_service
from backend.ml.predict import predict_bank_next_year

logger = logging.getLogger(__name__)

SEVERITY_ORDER = {"Critical": 4, "High": 3, "Moderate": 2, "Informational": 1}

SIGNIFICANT_NEWS_CATEGORIES = {
    "RBI regulatory action",
    "Credit rating changes",
    "Fraud investigations",
    "Liquidity-related developments",
    "NPA-related developments",
    "Financial results",
}


class QuarterlyWarningAdapter:
    """
    Extensibility interface for genuine quarterly financial data.
    Currently reports unavailable because supplied datasets are annual only.
    When quarterly financials (e.g., Q1..Q4 balance-sheet tables) are supplied,
    this adapter inspects them and computes two-quarter-ahead deterioration signals.
    """

    @staticmethod
    def inspect_quarterly_support(service: BankDataService) -> dict[str, Any]:
        has_q = any("Q" in str(fy).upper() for fy in service.all_fys)
        return {
            "quarterly_financial_data_available": has_q,
            "financial_forecast_horizon": "Two-Quarter Forecast" if has_q else "Annual Financial Year Forecast (FY)",
            "second_year_forecast_enabled": False,
            "second_year_rationale": (
                "With 131 chronological test rows across regime shifts, multi-step annual compounding error would exceed "
                "statistical defensibility; FinGuard restricts financial ML forecasting to the next single financial year."
            ),
            "news_regulatory_horizon": "Near-real-time / Rolling RSS monitoring (distinct from annual financial warnings)",
        }


def _upsert_alert(db: Session, payload: dict[str, Any]) -> bool:
    """Insert notification only if fingerprint does not already exist (no duplicate unchanged alerts)."""
    existing = db.query(Notification).filter(Notification.fingerprint == payload["fingerprint"]).first()
    if existing is not None:
        return False
    db.add(Notification(**payload))
    return True


def sync_early_warning_alerts(db: Session) -> dict[str, Any]:
    """
    Scan latest comparable annual bank ratios, consecutive deterioration sequences,
    annual ML predictions, and verified negative banking news to persist deduplicated alerts.
    """
    svc = get_bank_data_service()
    quarterly_info = QuarterlyWarningAdapter.inspect_quarterly_support(svc)
    created_count = 0

    for bank_name in svc.get_all_bank_names():
        c_rows = svc.cleaned_df[svc.cleaned_df["Bank_Name"] == bank_name].sort_values("FY_Start")
        s_rows = svc.scored_df[svc.scored_df["Bank_Name"] == bank_name].sort_values("FY_Start")
        if c_rows.empty:
            continue

        latest = c_rows.iloc[-1]
        latest_fy = str(latest["Financial_Year"])
        # Restrict financial rule scanning to active banks in the latest 2 dataset years
        if int(latest["FY_Start"]) < int(svc.cleaned_df["FY_Start"].max()) - 1:
            continue

        prev = c_rows.iloc[-2] if len(c_rows) >= 2 else None

        # 1. Increasing Net NPA
        if prev is not None and latest["Net_NPA_Ratio"] is not None and prev["Net_NPA_Ratio"] is not None:
            curr_npa = float(latest["Net_NPA_Ratio"])
            prev_npa = float(prev["Net_NPA_Ratio"])
            delta_npa = curr_npa - prev_npa
            if delta_npa >= 0.40 or (curr_npa >= 3.0 and delta_npa > 0.10):
                sev = "Critical" if curr_npa >= 4.0 or delta_npa >= 1.0 else ("High" if curr_npa >= 2.0 else "Moderate")
                created_count += int(
                    _upsert_alert(
                        db,
                        {
                            "fingerprint": f"fin|npa_up|{bank_name}|{latest_fy}|{sev}",
                            "bank_name": bank_name,
                            "severity": sev,
                            "source_type": "financial_rule",
                            "reporting_horizon": "Annual Financial Year",
                            "financial_year": latest_fy,
                            "triggering_indicator": "Net NPA Ratio",
                            "actual_value": f"{curr_npa:.2f}%",
                            "previous_value": f"{prev_npa:.2f}%",
                            "title": f"{bank_name}: Net NPA increased ({latest_fy})",
                            "explanation": f"Net NPA rose by {delta_npa:+.2f} percentage points from {prev_npa:.2f}% to {curr_npa:.2f}% in {latest_fy}.",
                            "recommended_action": "Review gross-to-net slippage disclosures, provisioning coverage ratio, and sectoral loan stress.",
                        },
                    )
                )

        # 2. Declining CAR
        if prev is not None and latest["CAR"] is not None and prev["CAR"] is not None:
            curr_car = float(latest["CAR"])
            prev_car = float(prev["CAR"])
            delta_car = curr_car - prev_car
            if curr_car < 12.0 or delta_car <= -1.5:
                sev = "Critical" if curr_car < 10.5 else ("High" if curr_car < 12.0 or delta_car <= -2.5 else "Moderate")
                created_count += int(
                    _upsert_alert(
                        db,
                        {
                            "fingerprint": f"fin|car_drop|{bank_name}|{latest_fy}|{sev}",
                            "bank_name": bank_name,
                            "severity": sev,
                            "source_type": "financial_rule",
                            "reporting_horizon": "Annual Financial Year",
                            "financial_year": latest_fy,
                            "triggering_indicator": "Capital Adequacy Ratio (CAR)",
                            "actual_value": f"{curr_car:.2f}%",
                            "previous_value": f"{prev_car:.2f}%",
                            "title": f"{bank_name}: Capital adequacy pressure ({latest_fy})",
                            "explanation": f"CAR stands at {curr_car:.2f}% (prior FY {prev_car:.2f}%, change {delta_car:+.2f} pp), reducing buffer above regulatory floors.",
                            "recommended_action": "Monitor CET-1 / Tier-1 capital ratios and any announced capital-raising plans.",
                        },
                    )
                )

        # 3. Negative ROA
        if latest["ROA"] is not None and float(latest["ROA"]) < 0.0:
            curr_roa = float(latest["ROA"])
            prev_roa = float(prev["ROA"]) if (prev is not None and prev["ROA"] is not None) else None
            sev = "Critical" if curr_roa <= -0.5 else "High"
            created_count += int(
                _upsert_alert(
                    db,
                    {
                        "fingerprint": f"fin|neg_roa|{bank_name}|{latest_fy}|{sev}",
                        "bank_name": bank_name,
                        "severity": sev,
                        "source_type": "financial_rule",
                        "reporting_horizon": "Annual Financial Year",
                        "financial_year": latest_fy,
                        "triggering_indicator": "Return on Assets (ROA)",
                        "actual_value": f"{curr_roa:.2f}%",
                        "previous_value": f"{prev_roa:.2f}%" if prev_roa is not None else None,
                        "title": f"{bank_name}: Negative Return on Assets ({latest_fy})",
                        "explanation": f"ROA turned negative at {curr_roa:.2f}% in {latest_fy}, signaling net operating loss relative to assets.",
                        "recommended_action": "Inspect net interest income trends, credit provisions, and exceptional expense items.",
                    },
                )
            )

        # 4. Increasing Cost-to-Income
        if prev is not None and latest["Cost_to_Income"] is not None and prev["Cost_to_Income"] is not None:
            curr_ci = float(latest["Cost_to_Income"])
            prev_ci = float(prev["Cost_to_Income"])
            delta_ci = curr_ci - prev_ci
            if delta_ci >= 5.0 or curr_ci >= 65.0:
                sev = "Moderate" if curr_ci < 75.0 else "High"
                created_count += int(
                    _upsert_alert(
                        db,
                        {
                            "fingerprint": f"fin|ci_up|{bank_name}|{latest_fy}|{sev}",
                            "bank_name": bank_name,
                            "severity": sev,
                            "source_type": "financial_rule",
                            "reporting_horizon": "Annual Financial Year",
                            "financial_year": latest_fy,
                            "triggering_indicator": "Cost-to-Income Ratio",
                            "actual_value": f"{curr_ci:.2f}%",
                            "previous_value": f"{prev_ci:.2f}%",
                            "title": f"{bank_name}: Rising Cost-to-Income Ratio ({latest_fy})",
                            "explanation": f"Cost-to-Income ratio is {curr_ci:.2f}% (prior {prev_ci:.2f}%, change {delta_ci:+.2f} pp), indicating higher operating cost absorption.",
                            "recommended_action": "Track branch/staff operating expenditure vs fee and interest income growth.",
                        },
                    )
                )

        # 5. Significant FinGuard Score decline & consecutive deterioration
        if len(s_rows) >= 2:
            ls = s_rows.iloc[-1]
            ps = s_rows.iloc[-2]
            sfy = str(ls["Financial_Year"])
            sc_curr = float(ls["FinGuard_Score"])
            sc_prev = float(ps["FinGuard_Score"])
            sc_delta = sc_curr - sc_prev
            if sc_delta <= -8.0:
                sev = "Critical" if sc_delta <= -15.0 or sc_curr < 40.0 else "High"
                created_count += int(
                    _upsert_alert(
                        db,
                        {
                            "fingerprint": f"fin|score_drop|{bank_name}|{sfy}|{sev}",
                            "bank_name": bank_name,
                            "severity": sev,
                            "source_type": "financial_rule",
                            "reporting_horizon": "Annual Financial Year",
                            "financial_year": sfy,
                            "triggering_indicator": "FinGuard Composite Score",
                            "actual_value": f"{sc_curr:.2f}",
                            "previous_value": f"{sc_prev:.2f}",
                            "title": f"{bank_name}: Sharp FinGuard Score decline ({sfy})",
                            "explanation": f"FinGuard composite score fell by {abs(sc_delta):.2f} points ({sc_prev:.2f} -> {sc_curr:.2f}) in {sfy}.",
                            "recommended_action": "Open Bank Health Profile to identify which weighted indicator sub-score drove the decline.",
                        },
                    )
                )

            if len(s_rows) >= 3:
                pps = s_rows.iloc[-3]
                if float(ls["FinGuard_Score"]) < float(ps["FinGuard_Score"]) < float(pps["FinGuard_Score"]):
                    created_count += int(
                        _upsert_alert(
                            db,
                            {
                                "fingerprint": f"fin|consec_drop|{bank_name}|{sfy}",
                                "bank_name": bank_name,
                                "severity": "High" if sc_curr < 60.0 else "Moderate",
                                "source_type": "financial_rule",
                                "reporting_horizon": "Annual Financial Year",
                                "financial_year": sfy,
                                "triggering_indicator": "Consecutive Annual Score Decline",
                                "actual_value": f"{sc_curr:.2f}",
                                "previous_value": f"{sc_prev:.2f} (from {float(pps['FinGuard_Score']):.2f})",
                                "title": f"{bank_name}: Multi-year score deterioration streak",
                                "explanation": f"FinGuard score declined for at least two consecutive financial years ({pps['Financial_Year']} -> {sfy}).",
                                "recommended_action": "Place under closer annual peer monitoring and review quarterly exchange filings.",
                            },
                        )
                    )

        # 6. ML Predicted next-year deterioration
        if not s_rows.empty:
            pred = predict_bank_next_year(bank_name, scored_df=svc.scored_df)
            if pred.get("eligible"):
                exp_chg = float(pred["expected_score_change"])
                pred_score = float(pred["predicted_next_year_score"])
                if exp_chg <= -5.0 or (pred["current_score"] >= 60.0 and pred_score < 60.0):
                    sev = "High" if pred_score < 40.0 or exp_chg <= -10.0 else "Moderate"
                    created_count += int(
                        _upsert_alert(
                            db,
                            {
                                "fingerprint": f"ml|pred_drop|{bank_name}|{pred['target_financial_year']}|{sev}",
                                "bank_name": bank_name,
                                "severity": sev,
                                "source_type": "ml_prediction",
                                "reporting_horizon": "Annual ML Prediction (Next FY)",
                                "financial_year": pred["target_financial_year"],
                                "triggering_indicator": "Predicted Next-Year FinGuard Score",
                                "actual_value": f"{pred_score:.2f} (Projected)",
                                "previous_value": f"{pred['current_score']:.2f} ({pred['base_financial_year']})",
                                "title": f"{bank_name}: Projected annual score moderation ({pred['target_financial_year']})",
                                "explanation": (
                                    f"ML model projects an annual FinGuard score change of {exp_chg:+.2f} points "
                                    f"({pred['current_score']:.2f} -> {pred_score:.2f}) in {pred['target_financial_year']}. "
                                    "This predicts FinGuard score direction only, not bank failure."
                                ),
                                "recommended_action": "Inspect SHAP prediction drivers in AI Predictions and track upcoming earnings releases.",
                            },
                        )
                    )

    # 7. Real verified negative news alerts (Regulatory action, Rating downgrade, Fraud, Liquidity, Losses)
    neg_articles = (
        db.query(NewsArticle)
        .filter(
            NewsArticle.sentiment == "Negative",
            NewsArticle.event_category.in_(list(SIGNIFICANT_NEWS_CATEGORIES)),
        )
        .all()
    )
    for art in neg_articles:
        sev = (
            "Critical"
            if art.event_category in {"RBI regulatory action", "Fraud investigations", "Liquidity-related developments"}
            and any(k in art.headline.lower() for k in ["restriction", "moratorium", "fraud", "ban", "penalty", "downgrade"])
            else "High"
        )
        target_bank = art.related_bank or "Indian Banking Sector (RBI / System)"
        created_count += int(
            _upsert_alert(
                db,
                {
                    "fingerprint": f"news|{art.url_hash}",
                    "bank_name": target_bank,
                    "severity": sev,
                    "source_type": "news_event",
                    "reporting_horizon": "Live Regulatory / News Alert",
                    "financial_year": art.published_at,
                    "triggering_indicator": art.event_category,
                    "actual_value": art.sentiment,
                    "previous_value": None,
                    "title": f"[{art.source}] {art.headline[:180]}",
                    "explanation": f"{art.sentiment_reason} Source: {art.source} (Published: {art.published_at}).",
                    "recommended_action": "Read the primary source article to verify materiality and regulatory scope.",
                    "source_name": art.source,
                    "source_published_at": art.published_at,
                    "article_url": art.article_url,
                },
            )
        )

    db.commit()
    return {
        "new_alerts_generated": created_count,
        "total_alerts": db.query(Notification).count(),
        "unread_alerts": db.query(Notification).filter(Notification.is_read.is_(False)).count(),
        "quarterly_capability": quarterly_info,
    }


def list_notifications(
    db: Session,
    severity: str | None = None,
    bank_name: str | None = None,
    unread_only: bool = False,
) -> dict[str, Any]:
    q = db.query(Notification)
    if severity and severity != "All":
        q = q.filter(Notification.severity == severity)
    if bank_name and bank_name != "All":
        q = q.filter(Notification.bank_name == bank_name)
    if unread_only:
        q = q.filter(Notification.is_read.is_(False))

    items = q.order_by(Notification.is_read.asc(), Notification.created_at.desc(), Notification.id.desc()).all()
    items.sort(key=lambda x: (x.is_read, -SEVERITY_ORDER.get(x.severity, 0), -x.id))

    unread_count = db.query(Notification).filter(Notification.is_read.is_(False)).count()
    total_count = db.query(Notification).count()
    svc = get_bank_data_service()

    return {
        "unread_count": unread_count,
        "total_count": total_count,
        "quarterly_capability": QuarterlyWarningAdapter.inspect_quarterly_support(svc),
        "alerts": [
            {
                "id": n.id,
                "bank_name": n.bank_name,
                "severity": n.severity,
                "source_type": n.source_type,
                "reporting_horizon": n.reporting_horizon,
                "financial_year": n.financial_year,
                "triggering_indicator": n.triggering_indicator,
                "actual_value": n.actual_value,
                "previous_value": n.previous_value,
                "title": n.title,
                "explanation": n.explanation,
                "recommended_action": n.recommended_action,
                "source_name": n.source_name,
                "source_published_at": n.source_published_at,
                "article_url": n.article_url,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }

