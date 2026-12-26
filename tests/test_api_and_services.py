"""Automated integration tests for FinGuard FastAPI endpoints, SQLite persistence, warnings, news, and reports."""

from pathlib import Path
from urllib.parse import quote

import openpyxl
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.news_service import classify_event_and_sentiment, match_related_bank


def test_api_health_and_overview():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        ov = client.get("/api/overview")
        assert ov.status_code == 200
        data = ov.json()
        assert data["total_banks_covered"] == 75
        assert data["total_historical_records"] == 1031
        assert data["total_scored_records"] == 817
        assert data["latest_financial_year"] == "2024-25"
        assert data["quarterly_data_available"] is False


def test_explore_profile_and_simulator():
    with TestClient(app) as client:
        banks_res = client.get("/api/banks?bank_type=Private+Sector+Bank&sort_by=fin_guard_score&sort_order=desc")
        assert banks_res.status_code == 200
        assert banks_res.json()["total"] > 0

        hdfc = client.get(f"/api/banks/{quote('HDFC BANK LIMITED')}")
        assert hdfc.status_code == 200
        prof = hdfc.json()
        assert prof["summary"]["bank_type"] == "Private Sector Bank"
        assert len(prof["history"]) >= 15
        assert prof["prediction"]["eligible"] is True

        # IDBI reclassification disclosure check
        idbi = client.get(f"/api/banks/{quote('IDBI BANK LIMITED')}")
        assert idbi.status_code == 200
        assert "Public Sector Bank" in idbi.json()["category_reclassification_note"]
        assert "Private Sector Bank" in idbi.json()["category_reclassification_note"]

        # Payments Bank excluded from scoring
        paytm = client.get(f"/api/banks/{quote('PAYTM PAYMENTS BANK LIMITED')}")
        assert paytm.status_code == 200
        assert paytm.json()["summary"]["score_eligible"] is False

        # What-If simulation check
        sim = client.post(
            "/api/simulate",
            json={
                "bank_name": "HDFC BANK LIMITED",
                "net_npa_ratio": 0.2,
                "car": 20.0,
                "roa": 2.1,
                "cost_to_income": 35.0,
            },
        )
        assert sim.status_code == 200
        assert sim.json()["is_simulation"] is True
        assert 0 <= sim.json()["simulated_score"] <= 100


def test_compare_and_rankings_peer_separation():
    with TestClient(app) as client:
        # Cross-category comparison must warn transparently
        cmp_res = client.post(
            "/api/compare",
            json={"bank_names": ["HDFC BANK LIMITED", "STATE BANK OF INDIA", "AU SMALL FINANCE BANK LIMITED"]},
        )
        assert cmp_res.status_code == 200
        cdata = cmp_res.json()
        assert cdata["peer_compatible"] is False
        assert "multiple RBI bank categories" in cdata["compatibility_warning"]

        # Rankings for SFBs separated cleanly
        rk_sfb = client.get("/api/rankings?bank_type=Small+Finance+Bank&financial_year=2024-25")
        assert rk_sfb.status_code == 200
        assert all(r["bank_type"] == "Small Finance Bank" for r in rk_sfb.json()["rankings"])

        rk_priv = client.get("/api/rankings?bank_type=Private+Sector+Bank&financial_year=2024-25")
        assert rk_priv.status_code == 200
        scores = [r["fin_guard_score"] for r in rk_priv.json()["rankings"]]
        assert scores == sorted(scores, reverse=True)


def test_alerts_deduplication_and_persistence():
    with TestClient(app) as client:
        a1 = client.post("/api/alerts/sync").json()
        count_before = a1["total_alerts"]
        # Second sync under unchanged dataset must produce zero duplicate alerts
        a2 = client.post("/api/alerts/sync").json()
        assert a2["new_alerts_generated"] == 0
        assert a2["total_alerts"] == count_before

        alerts_list = client.get("/api/alerts").json()
        assert alerts_list["quarterly_capability"]["quarterly_financial_data_available"] is False
        if alerts_list["alerts"]:
            first_id = alerts_list["alerts"][0]["id"]
            r = client.post(f"/api/alerts/{first_id}/read")
            assert r.status_code == 200
            assert r.json()["is_read"] is True


def test_news_classification_and_bank_matching():
    matched = match_related_bank("RBI imposes monetary penalty on HDFC Bank over compliance gaps", ["HDFC BANK LIMITED"])
    assert matched == "HDFC BANK LIMITED"

    cls = classify_event_and_sentiment(
        "RBI imposes penalty on bank for regulatory violation",
        "Reserve Bank of India cited lapses in KYC compliance.",
    )
    assert cls["sentiment"] == "Negative"
    assert cls["event_category"] == "RBI regulatory action"
    assert "Negative" in cls["sentiment_reason"]


def test_pdf_and_excel_report_generation_and_safe_download():
    with TestClient(app) as client:
        pdf_res = client.post(
            "/api/reports/generate",
            json={"bank_name": "STATE BANK OF INDIA", "historical_period": "last_5", "report_format": "pdf"},
        )
        assert pdf_res.status_code == 200
        pdf_meta = pdf_res.json()
        dl_pdf = client.get(pdf_meta["download_url"])
        assert dl_pdf.status_code == 200
        assert dl_pdf.content.startswith(b"%PDF")

        xlsx_res = client.post(
            "/api/reports/generate",
            json={"bank_name": "HDFC BANK LIMITED", "historical_period": "all", "report_format": "xlsx"},
        )
        assert xlsx_res.status_code == 200
        xlsx_meta = xlsx_res.json()
        dl_xlsx = client.get(xlsx_meta["download_url"])
        assert dl_xlsx.status_code == 200

        wb_path = Path("reports") / xlsx_meta["filename"]
        wb = openpyxl.load_workbook(wb_path)
        assert set(wb.sheetnames) >= {
            "Bank_Overview",
            "Historical_Indicators",
            "AI_Prediction",
            "Early_Warnings",
            "Relevant_News",
            "Methodology",
        }

        # Path traversal block check
        bad = client.get("/api/reports/download/..secret.pdf")
        assert bad.status_code in (400, 404)

