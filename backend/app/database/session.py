"""SQLite database session & controlled schema initialization."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
    return create_engine(settings.database_url, connect_args=connect_args, future=True)


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables cleanly and seed default preference row if absent."""
    from backend.app.models.entities import UserPreference  # noqa: F401

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        pref = db.query(UserPreference).filter(UserPreference.id == 1).first()
        if pref is None:
            pref = UserPreference(
                id=1,
                default_bank_category="Private Sector Bank",
                alert_min_severity="Informational",
                news_live_enabled=get_settings().news_live_enabled,
                recently_viewed_json="[]",
            )
            db.add(pref)
            db.commit()
    finally:
        db.close()

