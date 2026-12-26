"""Core configuration management via environment variables (no hardcoded secrets)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "FinGuard")
        self.app_env: str = os.getenv("APP_ENV", "development")
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()

        self.api_host: str = os.getenv("API_HOST", "127.0.0.1")
        self.api_port: int = int(os.getenv("API_PORT", "8000"))

        cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        self.cors_origins: list[str] = [o.strip() for o in cors_raw.split(",") if o.strip()]

        db_url = os.getenv("DATABASE_URL", "sqlite:///./finguard.db")
        if db_url.startswith("sqlite:///./"):
            rel_name = db_url.replace("sqlite:///./", "", 1)
            db_path = (PROJECT_ROOT / rel_name).resolve()
            db_url = f"sqlite:///{db_path.as_posix()}"
        self.database_url: str = db_url

        self.dataset_xlsx_path: Path = PROJECT_ROOT / "dataset" / "FinGuard_Cleaned_Historical_Dataset.xlsx"
        self.dataset_csv_path: Path = PROJECT_ROOT / "dataset" / "FinGuard_ML_Training_Dataset.csv"
        self.models_dir: Path = PROJECT_ROOT / "models"
        self.reports_dir: Path = PROJECT_ROOT / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)

        self.news_live_enabled: bool = os.getenv("NEWS_LIVE_ENABLED", "true").lower() in {"1", "true", "yes"}
        self.news_timeout_seconds: int = int(os.getenv("NEWS_REQUEST_TIMEOUT_SECONDS", "10"))
        rss_raw = os.getenv(
            "NEWS_RSS_URLS",
            "https://www.rbi.org.in/pressreleases_rss.xml,"
            "https://www.rbi.org.in/notifications_rss.xml,"
            "https://news.google.com/rss/search?q=Indian+banking+RBI+NPA+OR+HDFC+OR+SBI+OR+ICICI+when:14d&hl=en-IN&gl=IN&ceid=IN:en",
        )
        self.news_rss_urls: list[str] = [u.strip() for u in rss_raw.split(",") if u.strip()]
        self.newsapi_key: str = os.getenv("NEWSAPI_KEY", "").strip()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

