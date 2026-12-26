# FinGuard — AI-Powered Bank Financial Health Intelligence

FinGuard is a full-stack financial health intelligence application designed to make Indian banking health data transparent, explainable, and accessible for everyday users as well as analysts.

## Architecture Overview

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons, React Router v7.
- **Backend (`backend/app/`)**: Python FastAPI, Pydantic v2, SQLAlchemy + SQLite (`finguard.db`), ReportLab (PDF), Pandas + OpenPyXL (Excel).
- **Machine Learning (`backend/ml/`)**: Pandas, NumPy, Scikit-learn, Joblib, SHAP (`TreeExplainer` / `Explainer`).
- **Datasets (`dataset/`)**: Unmodified original RBI annual bank datasets:
  - `dataset/FinGuard_Cleaned_Historical_Dataset.xlsx` (1,031 bank-year records across 75 banks, FY `2004-05` to `2024-25`, 817 scored records across 63 banks)
  - `dataset/FinGuard_ML_Training_Dataset.csv` (691 lag-aligned consecutive records across 62 banks: `Train=560`, `Test=131`)

## Key Features

1. **Home Overview**: Real sector KPIs, quick bank search, recently viewed banks, top early warnings, and latest verified banking news.
2. **Explore Banks**: Search and filter by RBI bank category (`Public Sector Bank`, `Private Sector Bank`, `Small Finance Bank`, `Payments Bank`), FinGuard health band, and financial year.
3. **Individual Bank Health Profile & What-If Simulator**:
   - Plain-language indicator breakdowns (`Net NPA Ratio` 40%, `CAR` 26.67%, `ROA` 26.67%, `Cost-to-Income` 6.67%).
   - Historical FinGuard score and ratio charts.
   - Non-causal explanation of improving drivers, deteriorating drivers, highest-risk sub-score, and monitoring items.
   - Interactive **What-If Simulator** using the exact category peer-percentile scoring engine without altering historical data.
4. **AI Annual Bank Health Prediction**:
   - Chronologically split ML pipeline (`Train`: target FY `2009-10`–`2021-22`; `Test`: target FY `2022-23`–`2024-25`) with strict leakage prevention.
   - Selected Model: **HistGradientBoosting Regressor (Residual L1)** predicting score change anchored on `Current_FinGuard_Score`, outperforming the persistence baseline on the chronological Test split (`MAE 10.9287 vs 11.1198`, `RMSE 14.3123 vs 14.9628`, `R² 0.4515 vs 0.4005`).
   - SHAP local explanations and explicit SFB/regime-shift limitations.
5. **Compare Banks**: Multi-bank side-by-side table, historical score chart, AI projections, strongest/weakest highlights, cross-category peer limitation warnings, and downloadable comparison Excel export.
6. **Bank Rankings**: Category-separated peer rankings (SFBs separated from Public & Private banks), year-over-year rank movement, Top 10 & Monitoring Required lists, and transparent exclusion notes.
7. **News & Sentiment Zone**: Live RSS ingestion (RBI Press Releases, RBI Notifications, Indian banking news feeds, optional NewsAPI key via `.env`), matched bank tagging, event categorization, and explainable sentiment classification.
8. **Early-Warning System & Persistent Notification Center**: SQLite-backed deduplicated alerts from ratio deterioration rules, annual ML forecasts, and verified negative regulatory/risk news. Includes an extensible `QuarterlyWarningAdapter` while explicitly labeling financial forecasts as annual because only annual financial data is supplied.
9. **Downloadable Bank Reports**: On-demand FinGuard-branded PDF dossiers (ReportLab) and multi-sheet Excel workbooks (OpenPyXL).
10. **Settings**: Persistent preferences, watchlist/saved banks, and live dataset validation summary.

## Local Setup & Running Instructions

### 1. Environment Setup

Copy `.env.example` to `.env` (already pre-configured for local development without paid API keys; optional `NEWSAPI_KEY` may be added):

```bash
cp .env.example .env
```

### 2. Backend Setup & ML Training

```bash
pip install -r backend/requirements.txt

# Inspect and validate datasets
python -m backend.ml.data_validation

# Verify 100% historical FinGuard score reproduction
python -m backend.ml.scoring

# Train and evaluate chronological ML models -> saves artifacts to models/
python -m backend.ml.train_model

# Start FastAPI server on http://127.0.0.1:8000
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173` in your browser.

### 4. Automated Tests

Run the full Python test suite (dataset validation, scoring reproduction, ML leakage & baseline checks, FastAPI endpoints, deduplicated SQLite alerts, news classification, PDF & Excel report generation):

```bash
pytest -v
```

Verify frontend TypeScript compilation and production bundling:

```bash
cd frontend
npm run build
```

## Disclaimers & Methodology Limitations

- **FinGuard Score Bands (`Safe` 80–100, `Caution` 60–79, `At-Risk` 40–59, `Critical` 0–39)** are FinGuard project-defined relative peer benchmarks within each bank category and are **NOT** official RBI supervisory ratings.
- **AI Predictions** forecast next financial year's FinGuard composite score on an annual basis and do **NOT** predict bank failure, insolvency, or regulatory enforcement.
- **Annual Frequency**: Both supplied datasets contain annual financial-year records only. Quarterly ratios and two-quarter financial warnings are never fabricated.
- **Missing Ratios**: Missing indicators are never replaced with zero or silently imputed.

