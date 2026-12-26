"""
FinGuard Bank-Specific & Comparison PDF / Excel Report Generator.

- PDF reports generated with ReportLab (includes branding, bank overview, 4 indicators,
  historical performance table + vector trend chart, AI prediction, early-warning alerts,
  relevant verified news, risk factors, methodology, limitations & disclaimers).
- Excel reports generated with Pandas + OpenPyXL across structured sheets.
- Never fabricates missing ratios or news entries.
- Persists generated report metadata to SQLite and uses safe filename sanitization.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.entities import GeneratedReport, NewsArticle, Notification
from backend.app.services.bank_data_service import get_bank_data_service

NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
TEAL = colors.HexColor("#0F766E")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")


def _safe_slug(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return cleaned[:60] or "Bank"


def _filter_history(history: list[dict[str, Any]], period: str) -> list[dict[str, Any]]:
    if period == "last_3":
        return history[-3:]
    if period == "last_5":
        return history[-5:]
    return history


def _fmt(val: float | None, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{val:.2f}{suffix}"


def _build_score_chart(history: list[dict[str, Any]]) -> Drawing | None:
    scored = [(i, h["fin_guard_score"], h["financial_year"]) for i, h in enumerate(history) if h["fin_guard_score"] is not None]
    if len(scored) < 2:
        return None
    drawing = Drawing(460, 165)
    lp = LinePlot()
    lp.x = 45
    lp.y = 32
    lp.width = 395
    lp.height = 110
    lp.data = [[(idx, val) for idx, (_, val, _) in enumerate(scored)]]
    lp.lines[0].strokeColor = TEAL
    lp.lines[0].strokeWidth = 2
    lp.lines[0].symbol = makeMarker("Circle")
    lp.lines[0].symbol.fillColor = NAVY
    lp.yValueAxis.valueMin = 0
    lp.yValueAxis.valueMax = 100
    lp.yValueAxis.valueStep = 25
    lp.xValueAxis.valueMin = 0
    lp.xValueAxis.valueMax = max(1, len(scored) - 1)
    step = max(1, len(scored) // 6)
    lp.xValueAxis.labelTextFormat = lambda x: scored[int(round(x))][2] if 0 <= int(round(x)) < len(scored) and int(round(x)) % step == 0 else ""
    drawing.add(String(45, 150, "Historical FinGuard Score Trend (0-100)", fontSize=9, fillColor=NAVY))
    drawing.add(lp)
    return drawing


def generate_bank_report(
    db: Session,
    bank_name: str,
    financial_year: str | None = None,
    historical_period: str = "all",
    report_format: str = "pdf",
) -> dict[str, Any]:
    settings = get_settings()
    svc = get_bank_data_service()
    profile = svc.get_bank_profile(bank_name)
    summary = profile["summary"]

    # Determine selected FY snapshot cleanly
    history_all = profile["history"]
    selected_fy = financial_year or summary["latest_financial_year"]
    selected_row = next((h for h in history_all if h["financial_year"] == selected_fy), history_all[-1])
    history_subset = _filter_history(history_all, historical_period)

    alerts = (
        db.query(Notification)
        .filter(Notification.bank_name == bank_name)
        .order_by(Notification.created_at.desc())
        .limit(15)
        .all()
    )
    news_items = (
        db.query(NewsArticle)
        .filter(NewsArticle.related_bank == bank_name)
        .order_by(NewsArticle.published_at.desc())
        .limit(10)
        .all()
    )

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = _safe_slug(bank_name)
    ext = "pdf" if report_format == "pdf" else "xlsx"
    filename = f"FinGuard_{slug}_{selected_fy}_{ts}.{ext}"
    output_path = (settings.reports_dir / filename).resolve()
    if output_path.parent != settings.reports_dir.resolve():
        raise ValueError("Unsafe report file path.")

    if report_format == "pdf":
        _write_bank_pdf(output_path, profile, selected_row, history_subset, alerts, news_items)
    else:
        _write_bank_excel(output_path, profile, selected_row, history_subset, alerts, news_items)

    size_bytes = output_path.stat().st_size
    meta = GeneratedReport(
        bank_name=bank_name,
        financial_year=selected_fy,
        historical_period=historical_period,
        report_format=ext,
        filename=filename,
        file_size_bytes=size_bytes,
    )
    db.add(meta)
    db.commit()
    db.refresh(meta)

    return {
        "id": meta.id,
        "bank_name": bank_name,
        "financial_year": selected_fy,
        "historical_period": historical_period,
        "report_format": ext,
        "filename": filename,
        "file_size_bytes": size_bytes,
        "created_at": meta.created_at.isoformat(),
    }


def _write_bank_pdf(
    output_path: Path,
    profile: dict[str, Any],
    selected_row: dict[str, Any],
    history: list[dict[str, Any]],
    alerts: list[Notification],
    news_items: list[NewsArticle],
) -> None:
    summary = profile["summary"]
    pred = profile["prediction"]
    exp = profile["health_explanation"]

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("FGTitle", parent=styles["Title"], textColor=NAVY, fontSize=18, spaceAfter=4)
    h2_style = ParagraphStyle("FGH2", parent=styles["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("FGBody", parent=styles["BodyText"], textColor=SLATE, fontSize=9.5, leading=13)
    muted_style = ParagraphStyle("FGMuted", parent=styles["BodyText"], textColor=MUTED, fontSize=8.5, leading=11.5)

    story: list[Any] = []

    # 1. FinGuard branding & header
    story.append(Paragraph("FinGuard — Bank Financial Health Intelligence Report", title_style))
    story.append(
        Paragraph(
            f"Generated on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Source: Verified RBI Annual Bank Ratios & FinGuard Engine",
            muted_style,
        )
    )
    story.append(Spacer(1, 8))

    # 2-5. Bank name, category, selected FY, FinGuard score, category band
    overview_data = [
        ["Bank Name", summary["bank_name"], "Selected FY", selected_row["financial_year"]],
        ["Bank Category", summary["bank_type"], "FinGuard Score", _fmt(selected_row["fin_guard_score"])],
        ["Health Category", selected_row["score_band"] or "Excluded / N/A", "YoY Trend", summary["trend_direction"]],
    ]
    t_ov = Table(overview_data, colWidths=[3.4 * cm, 6.2 * cm, 3.4 * cm, 4.5 * cm])
    t_ov.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), NAVY),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t_ov)
    story.append(Spacer(1, 8))

    # 6. Financial indicators for selected FY
    story.append(Paragraph(f"Financial Indicators ({selected_row['financial_year']})", h2_style))
    ind_rows = [
        ["Indicator", "Actual Value", "Weight", "Peer Sub-Score", "Direction"],
        ["Net NPA Ratio", _fmt(selected_row["net_npa_ratio"], "%"), "40.00%", _fmt(selected_row["sub_scores"]["net_npa"]), "Lower is better"],
        ["Capital Adequacy Ratio (CAR)", _fmt(selected_row["car"], "%"), "26.67%", _fmt(selected_row["sub_scores"]["car"]), "Higher is better"],
        ["Return on Assets (ROA)", _fmt(selected_row["roa"], "%"), "26.67%", _fmt(selected_row["sub_scores"]["roa"]), "Higher is better"],
        ["Cost-to-Income Ratio", _fmt(selected_row["cost_to_income"], "%"), "6.67%", _fmt(selected_row["sub_scores"]["cost_to_income"]), "Lower is better"],
    ]
    t_ind = Table(ind_rows, colWidths=[5.2 * cm, 2.8 * cm, 2.2 * cm, 3.1 * cm, 4.2 * cm])
    t_ind.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t_ind)

    # 7 & 8. Historical Performance & Score Trend Chart
    story.append(Paragraph("Historical Financial Performance & Score Trend", h2_style))
    chart = _build_score_chart(history)
    if chart is not None:
        story.append(chart)
        story.append(Spacer(1, 6))

    hist_rows = [["FY", "Net NPA", "CAR", "ROA", "Cost/Inc", "Score", "Band"]]
    for h in history:
        hist_rows.append(
            [
                h["financial_year"],
                _fmt(h["net_npa_ratio"], "%"),
                _fmt(h["car"], "%"),
                _fmt(h["roa"], "%"),
                _fmt(h["cost_to_income"], "%"),
                _fmt(h["fin_guard_score"]),
                h["score_band"] or "Excluded",
            ]
        )
    t_hist = Table(hist_rows, colWidths=[2.1 * cm, 2.3 * cm, 2.2 * cm, 2.1 * cm, 2.5 * cm, 2.3 * cm, 4.0 * cm])
    t_hist.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SLATE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("PADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(t_hist)

    # 9. AI Prediction
    story.append(Paragraph("AI Annual Health Score Prediction", h2_style))
    if pred.get("eligible"):
        story.append(
            Paragraph(
                f"Target Financial Year: <b>{pred['target_financial_year']}</b> | "
                f"Current Score ({pred['base_financial_year']}): <b>{pred['current_score']:.2f}</b> | "
                f"Predicted Next-Year Score: <b>{pred['predicted_next_year_score']:.2f} ({pred['predicted_band']})</b> | "
                f"Expected Change: <b>{pred['expected_score_change']:+.2f}</b> ({pred['trajectory_status']}).<br/>"
                f"Model: {pred['model_summary']['model_name']} | "
                f"<i>Note: Predicts FinGuard composite score on an annual basis, NOT bank failure.</i>",
                body_style,
            )
        )
    else:
        story.append(Paragraph(f"Prediction Unavailable: {pred.get('reason')}", body_style))

    # 12. Risk Factor Explanation
    story.append(Paragraph("Explanation of Score Drivers & Key Risk Factors", h2_style))
    story.append(Paragraph(exp["why_score_changed"], body_style))
    if exp.get("highest_risk_indicator"):
        hr = exp["highest_risk_indicator"]
        story.append(Paragraph(f"Primary Risk Drag: <b>{hr['indicator']}</b> — {hr['note']}", body_style))
    for item in exp.get("what_to_monitor_next", [])[:3]:
        story.append(Paragraph(f"• {item}", body_style))

    # 10. Early-Warning Alerts
    story.append(Paragraph("Early-Warning Alerts Recorded", h2_style))
    if alerts:
        for a in alerts[:6]:
            story.append(Paragraph(f"• <b>[{a.severity}]</b> ({a.financial_year}) {a.title}: {a.explanation}", body_style))
    else:
        story.append(Paragraph("No active early-warning alerts currently recorded for this bank.", body_style))

    # 11. Relevant Verified News
    story.append(Paragraph("Verified Relevant Banking News", h2_style))
    if news_items:
        for n in news_items[:5]:
            story.append(Paragraph(f"• [{n.published_at} | {n.source} | {n.sentiment}] {n.headline}", body_style))
    else:
        story.append(Paragraph("No bank-matched articles found in the current live news cache.", body_style))

    # 13 & 14. Methodology, Limitations & Disclaimer
    story.append(Paragraph("Methodology, Limitations & Disclaimer", h2_style))
    story.append(
        Paragraph(
            "FinGuard calculates composite scores out of 100 using cumulative category peer percentiles across "
            "Net NPA (40.00%, lower better), CAR (26.67%, higher better), ROA (26.67%, higher better), and "
            "Cost-to-Income (6.67%, lower better), requiring MIN_REF = 20 category peer observations and zero missing indicators. "
            "Categories (Safe 80-100, Caution 60-79, At-Risk 40-59, Critical 0-39) are FinGuard project definitions and "
            "NOT official RBI ratings or supervisory classifications. Datasets contain annual FY observations only; quarterly "
            "ratios are never fabricated.",
            muted_style,
        )
    )

    doc.build(story)


def _write_bank_excel(
    output_path: Path,
    profile: dict[str, Any],
    selected_row: dict[str, Any],
    history: list[dict[str, Any]],
    alerts: list[Notification],
    news_items: list[NewsArticle],
) -> None:
    summary = profile["summary"]
    pred = profile["prediction"]

    overview_df = pd.DataFrame(
        [
            {"Field": "Bank Name", "Value": summary["bank_name"]},
            {"Field": "Bank Category", "Value": summary["bank_type"]},
            {"Field": "Selected Financial Year", "Value": selected_row["financial_year"]},
            {"Field": "FinGuard Score", "Value": selected_row["fin_guard_score"]},
            {"Field": "Health Category (FinGuard Band)", "Value": selected_row["score_band"] or "Excluded"},
            {"Field": "Net NPA Ratio (%)", "Value": selected_row["net_npa_ratio"]},
            {"Field": "CAR (%)", "Value": selected_row["car"]},
            {"Field": "ROA (%)", "Value": selected_row["roa"]},
            {"Field": "Cost-to-Income Ratio (%)", "Value": selected_row["cost_to_income"]},
            {"Field": "YoY Trend Direction", "Value": summary["trend_direction"]},
        ]
    )

    hist_df = pd.DataFrame(
        [
            {
                "Financial_Year": h["financial_year"],
                "Bank_Type": h["bank_type"],
                "Net_NPA_Ratio_Pct": h["net_npa_ratio"],
                "CAR_Pct": h["car"],
                "ROA_Pct": h["roa"],
                "Cost_to_Income_Pct": h["cost_to_income"],
                "FinGuard_Score": h["fin_guard_score"],
                "Score_Band": h["score_band"],
                "Score_Eligible": h["score_eligible"],
                "Exclusion_Reason": h["exclusion_reason"],
            }
            for h in history
        ]
    )

    if pred.get("eligible"):
        pred_df = pd.DataFrame(
            [
                {
                    "Base_Financial_Year": pred["base_financial_year"],
                    "Target_Financial_Year": pred["target_financial_year"],
                    "Forecast_Horizon": pred["forecast_horizon"],
                    "Current_Score": pred["current_score"],
                    "Predicted_Next_Year_Score": pred["predicted_next_year_score"],
                    "Expected_Change": pred["expected_score_change"],
                    "Predicted_Band": pred["predicted_band"],
                    "Trajectory": pred["trajectory_status"],
                    "Model_Name": pred["model_summary"]["model_name"],
                }
            ]
        )
    else:
        pred_df = pd.DataFrame([{"Eligible": False, "Reason": pred.get("reason")}])

    alerts_df = pd.DataFrame(
        [
            {
                "Severity": a.severity,
                "Source_Type": a.source_type,
                "Period": a.financial_year,
                "Triggering_Indicator": a.triggering_indicator,
                "Actual_Value": a.actual_value,
                "Previous_Value": a.previous_value,
                "Title": a.title,
                "Explanation": a.explanation,
                "Recommended_Action": a.recommended_action,
            }
            for a in alerts
        ]
        or [{"Message": "No early-warning alerts recorded for this bank."}]
    )

    news_df = pd.DataFrame(
        [
            {
                "Published_Date": n.published_at,
                "Source": n.source,
                "Event_Category": n.event_category,
                "Sentiment": n.sentiment,
                "Headline": n.headline,
                "Sentiment_Explanation": n.sentiment_reason,
                "URL": n.article_url,
            }
            for n in news_items
        ]
        or [{"Message": "No matched articles currently stored."}]
    )

    meth_df = pd.DataFrame(
        [
            {"Note": "FinGuard Score Weights: Net NPA 40%, CAR 26.67%, ROA 26.67%, Cost-to-Income 6.67%."},
            {"Note": "Bands: Safe (80-100), Caution (60-79), At-Risk (40-59), Critical (0-39). Project definitions, not RBI ratings."},
            {"Note": "Missing ratios are never imputed as zero. Forecasts are annual (no quarterly ratio data supplied)."},
        ]
    )

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        overview_df.to_excel(writer, sheet_name="Bank_Overview", index=False)
        hist_df.to_excel(writer, sheet_name="Historical_Indicators", index=False)
        pred_df.to_excel(writer, sheet_name="AI_Prediction", index=False)
        alerts_df.to_excel(writer, sheet_name="Early_Warnings", index=False)
        news_df.to_excel(writer, sheet_name="Relevant_News", index=False)
        meth_df.to_excel(writer, sheet_name="Methodology", index=False)


def generate_comparison_excel(bank_names: list[str]) -> dict[str, Any]:
    """Generate downloadable Excel comparison workbook for selected banks."""
    settings = get_settings()
    svc = get_bank_data_service()
    comp = svc.compare_banks(bank_names)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"FinGuard_Comparison_{len(bank_names)}Banks_{ts}.xlsx"
    output_path = (settings.reports_dir / filename).resolve()

    summary_rows = []
    history_rows = []
    for item in comp["banks"]:
        s = item["summary"]
        p = item["prediction"]
        summary_rows.append(
            {
                "Bank_Name": s["bank_name"],
                "Bank_Type": s["bank_type"],
                "Latest_FY": s["latest_financial_year"],
                "FinGuard_Score": s["fin_guard_score"],
                "Score_Band": s["score_band"],
                "Trend_Direction": s["trend_direction"],
                "Net_NPA_Ratio": s["net_npa_ratio"],
                "CAR": s["car"],
                "ROA": s["roa"],
                "Cost_to_Income": s["cost_to_income"],
                "Predicted_Next_Score": p.get("predicted_next_year_score") if p.get("eligible") else None,
            }
        )
        for h in item["history"]:
            history_rows.append({"Bank_Name": s["bank_name"], "Bank_Type": s["bank_type"], **h})

    notes_df = pd.DataFrame(
        [
            {
                "Peer_Compatible": comp["peer_compatible"],
                "Categories_Present": ", ".join(comp["categories_present"]),
                "Compatibility_Note": comp["compatibility_warning"] or "All compared banks belong to the same RBI category.",
            }
        ]
    )

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        pd.DataFrame(summary_rows).to_excel(writer, sheet_name="Bank_Comparison", index=False)
        pd.DataFrame(history_rows).to_excel(writer, sheet_name="Historical_Scores", index=False)
        notes_df.to_excel(writer, sheet_name="Peer_Compatibility_Note", index=False)

    return {"filename": filename, "file_size_bytes": output_path.stat().st_size}

