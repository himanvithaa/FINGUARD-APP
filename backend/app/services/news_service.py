"""
FinGuard Real News & Explainable Sentiment Intelligence Service.

Retrieves genuine banking news via RSS feeds (RBI Press Releases / Notifications,
Indian banking news feeds) and optional NewsAPI (configured via .env NEWSAPI_KEY).
Never fabricates articles, headlines, dates, sources, or URLs.
"""

from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlparse

import feedparser
import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from backend.app.core.config import get_settings
from backend.app.models.entities import NewsArticle
from backend.app.services.bank_data_service import get_bank_data_service

logger = logging.getLogger(__name__)
_VADER = SentimentIntensityAnalyzer()

# Clean alias dictionary mapping common news mentions -> canonical FinGuard Bank_Name
BANK_ALIAS_MAP: dict[str, list[str]] = {
    "STATE BANK OF INDIA": ["state bank of india", "sbi"],
    "HDFC BANK LIMITED": ["hdfc bank"],
    "ICICI BANK LIMITED": ["icici bank"],
    "AXIS BANK LIMITED": ["axis bank"],
    "KOTAK MAHINDRA BANK LIMITED": ["kotak mahindra bank", "kotak bank"],
    "INDUSIND BANK LIMITED": ["indusind bank"],
    "YES BANK LIMITED": ["yes bank"],
    "IDBI BANK LIMITED": ["idbi bank"],
    "IDFC FIRST BANK LIMITED": ["idfc first bank", "idfc first"],
    "PUNJAB NATIONAL BANK": ["punjab national bank", "pnb"],
    "BANK OF BARODA": ["bank of baroda", "bob"],
    "CANARA BANK": ["canara bank"],
    "UNION BANK OF INDIA": ["union bank of india", "union bank"],
    "BANK OF INDIA": ["bank of india"],
    "INDIAN BANK": ["indian bank"],
    "CENTRAL BANK OF INDIA": ["central bank of india"],
    "UCO BANK": ["uco bank"],
    "BANK OF MAHARASHTRA": ["bank of maharashtra"],
    "INDIAN OVERSEAS BANK": ["indian overseas bank"],
    "PUNJAB & SIND BANK": ["punjab & sind bank", "punjab and sind bank"],
    "FEDERAL BANK LTD": ["federal bank"],
    "BANDHAN BANK LIMITED": ["bandhan bank"],
    "RBL BANK LIMITED": ["rbl bank"],
    "SOUTH INDIAN BANK LTD": ["south indian bank"],
    "KARUR VYSYA BANK LTD": ["karur vysya bank"],
    "CITY UNION BANK LIMITED": ["city union bank"],
    "KARNATAKA BANK LTD": ["karnataka bank"],
    "AU SMALL FINANCE BANK LIMITED": ["au small finance bank", "au bank"],
    "EQUITAS SMALL FINANCE BANK LIMITED": ["equitas small finance bank", "equitas sfb"],
    "UJJIVAN SMALL FINANCE BANK LIMITED": ["ujjivan small finance bank", "ujjivan sfb"],
    "JANA SMALL FINANCE BANK LIMITED": ["jana small finance bank", "jana sfb"],
    "SURYODAY SMALL FINANCE BANK LIMITED": ["suryoday small finance bank"],
    "UTKARSH SMALL FINANCE BANK LIMITED": ["utkarsh small finance bank"],
    "PAYTM PAYMENTS BANK LIMITED": ["paytm payments bank"],
    "AIRTEL PAYMENTS BANK LIMITED": ["airtel payments bank"],
    "JIO PAYMENTS BANK LIMITED": ["jio payments bank"],
    "FINO PAYMENTS BANK LIMITED": ["fino payments bank"],
}

EVENT_RULES: list[tuple[str, list[str]]] = [
    ("RBI regulatory action", ["rbi", "reserve bank", "penalty", "monetary penalty", "restriction", "supervisory", "pca", "directive", "embargo", "license"]),
    ("Fraud investigations", ["fraud", "scam", "embezzlement", "cbi", "ed probe", "investigation", "misappropriation"]),
    ("Credit rating changes", ["rating", "downgrade", "upgrade", "crisil", "icra", "care ratings", "fitch", "moody"]),
    ("NPA-related developments", ["npa", "non-performing", "bad loan", "slippage", "write-off", "provisioning", "recovery", "nclt"]),
    ("Liquidity-related developments", ["liquidity", "deposit outflow", "cd ratio", "lcr", "moratorium", "funding squeeze"]),
    ("Capital raising", ["capital raise", "qip", "tier-1", "tier 1", "tier-2", "tier 2", "fpo", "rights issue", "bond issue"]),
    ("Mergers and acquisitions", ["merger", "acquisition", "amalgamation", "stake sale", "buyout"]),
    ("Management changes", ["md & ceo", "ceo", "managing director", "resigns", "appointed", "board change"]),
    ("Financial results", ["q1", "q2", "q3", "q4", "fy25", "fy26", "net profit", "net loss", "quarterly results", "earnings"]),
]

NEGATIVE_RISK_TERMS = [
    "penalty", "fined", "restriction", "curb", "ban", "fraud", "downgrade", "loss", "losses",
    "slippage", "npa surge", "bad loan", "default", "moratorium", "scam", "probe", "violation",
    "shortfall", "concern", "warning", "liquidity crunch", "decline", "drop",
]

POSITIVE_TERMS = [
    "profit", "growth", "upgrade", "strong", "dividend", "surge", "record", "improves", "improvement",
    "capital raised", "lower npa", "healthy", "expansion", "approval", "outperform", "resilient",
]


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_date(raw_date: str | None) -> str:
    if not raw_date:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        dt = parsedate_to_datetime(raw_date)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return str(raw_date)[:25]


def _extract_source_name(entry: Any, feed_title: str, url: str) -> str:
    src = getattr(entry, "source", None)
    if isinstance(src, dict) and src.get("title"):
        return str(src["title"])[:150]
    if hasattr(src, "title") and src.title:
        return str(src.title)[:150]
    if "rbi.org.in" in url.lower():
        return "Reserve Bank of India (RBI)"
    if feed_title:
        return feed_title[:150]
    return urlparse(url).netloc or "Verified RSS Feed"


def match_related_bank(text: str, known_banks: list[str]) -> str | None:
    """Match headline+summary against known FinGuard dataset bank names/aliases."""
    low = text.lower()
    known_set = set(known_banks)
    for canonical, aliases in BANK_ALIAS_MAP.items():
        if canonical in known_set:
            for alias in aliases:
                if re.search(rf"\b{re.escape(alias)}\b", low):
                    return canonical
    # Fallback normalized full-name match
    for b in known_banks:
        short = re.sub(r"\b(LIMITED|LTD|BANK)\b", "", b, flags=re.IGNORECASE).strip()
        if len(short) >= 5 and re.search(rf"\b{re.escape(short.lower())}\b", low):
            return b
    return None


def classify_event_and_sentiment(headline: str, summary: str) -> dict[str, Any]:
    """Classify article into banking event category + explainable Positive/Neutral/Negative sentiment."""
    combined = f"{headline}. {summary}".strip()
    low = combined.lower()

    event_cat = "General banking"
    matched_cat_kw: list[str] = []
    for cat, kws in EVENT_RULES:
        hits = [kw for kw in kws if kw in low]
        if hits:
            event_cat = cat
            matched_cat_kw = hits
            break

    vader = _VADER.polarity_scores(combined)
    compound = float(vader["compound"])
    neg_hits = [w for w in NEGATIVE_RISK_TERMS if re.search(rf"\b{re.escape(w)}\b", low)]
    pos_hits = [w for w in POSITIVE_TERMS if re.search(rf"\b{re.escape(w)}\b", low)]

    adjusted = compound - 0.14 * len(neg_hits) + 0.10 * len(pos_hits)

    if adjusted <= -0.15 or (len(neg_hits) >= 1 and len(pos_hits) == 0 and compound <= 0.1):
        sentiment = "Negative"
        reasons = []
        if neg_hits:
            reasons.append(f"detected risk/adverse terms ({', '.join(neg_hits[:4])})")
        if compound < -0.05:
            reasons.append(f"negative VADER text polarity ({compound:.2f})")
        reason = "Classified Negative due to " + " and ".join(reasons) + ". Sentiment does not prove balance-sheet deterioration."
    elif adjusted >= 0.18 or (len(pos_hits) >= 2 and not neg_hits):
        sentiment = "Positive"
        reasons = []
        if pos_hits:
            reasons.append(f"detected constructive financial terms ({', '.join(pos_hits[:4])})")
        if compound > 0.05:
            reasons.append(f"positive VADER polarity ({compound:.2f})")
        reason = "Classified Positive based on " + " and ".join(reasons) + "."
    else:
        sentiment = "Neutral"
        reason = (
            f"Classified Neutral (balanced/informational tone; VADER polarity {compound:.2f}"
            + (f", topic cues: {', '.join(matched_cat_kw[:3])}" if matched_cat_kw else "")
            + ")."
        )

    return {
        "event_category": event_cat,
        "sentiment": sentiment,
        "sentiment_score": round(max(-1.0, min(1.0, adjusted)), 3),
        "sentiment_reason": reason,
    }


def fetch_and_store_live_news(db: Session, max_items_per_feed: int = 20) -> dict[str, Any]:
    """
    Fetch live articles from verified RSS feeds (and optional NewsAPI if configured).
    Stores new unique articles in SQLite and returns live status report.
    Never creates fake articles on failure.
    """
    settings = get_settings()
    if not settings.news_live_enabled:
        return {
            "live_enabled": False,
            "fetched_new": 0,
            "feed_errors": [],
            "status_message": "Live news retrieval is disabled in settings (.env NEWS_LIVE_ENABLED=false).",
        }

    known_banks = get_bank_data_service().get_all_bank_names()
    fetched_new = 0
    feed_statuses: list[dict[str, Any]] = []
    feed_errors: list[str] = []

    headers = {"User-Agent": "FinGuard-Research-Client/1.0 (+https://rbi.org.in)"}
    with httpx.Client(timeout=settings.news_timeout_seconds, follow_redirects=True, headers=headers) as client:
        for rss_url in settings.news_rss_urls:
            try:
                resp = client.get(rss_url)
                resp.raise_for_status()
                parsed = feedparser.parse(resp.text)
                feed_title = str(getattr(parsed.feed, "title", ""))
                entries = parsed.entries[:max_items_per_feed]
                added_here = 0
                for entry in entries:
                    link = str(getattr(entry, "link", "")).strip()
                    title = _clean_html(str(getattr(entry, "title", "")))
                    if not link or not title:
                        continue
                    url_hash = hashlib.sha256(link.encode("utf-8")).hexdigest()
                    if db.query(NewsArticle).filter(NewsArticle.url_hash == url_hash).first():
                        continue

                    summary = _clean_html(str(getattr(entry, "summary", "") or getattr(entry, "description", "")))
                    if not summary:
                        summary = title
                    pub = _normalize_date(getattr(entry, "published", None) or getattr(entry, "updated", None))
                    source = _extract_source_name(entry, feed_title, rss_url)
                    related_bank = match_related_bank(f"{title} {summary}", known_banks)
                    cls = classify_event_and_sentiment(title, summary)

                    article = NewsArticle(
                        url_hash=url_hash,
                        headline=title[:480],
                        summary=summary[:1500],
                        published_at=pub,
                        source=source,
                        related_bank=related_bank,
                        event_category=cls["event_category"],
                        sentiment=cls["sentiment"],
                        sentiment_score=cls["sentiment_score"],
                        sentiment_reason=cls["sentiment_reason"],
                        article_url=link,
                    )
                    db.add(article)
                    added_here += 1
                    fetched_new += 1

                db.commit()
                feed_statuses.append({"url": rss_url, "status": "ok", "entries_scanned": len(entries), "added": added_here})
            except Exception as exc:
                db.rollback()
                msg = f"Feed unavailable ({urlparse(rss_url).netloc}): {exc.__class__.__name__}"
                logger.warning("RSS fetch failed for %s: %s", rss_url, exc)
                feed_errors.append(msg)
                feed_statuses.append({"url": rss_url, "status": "error", "error": str(exc)})

        # Optional NewsAPI retrieval ONLY if API key is explicitly provided in .env
        if settings.newsapi_key:
            try:
                r = client.get(
                    "https://newsapi.org/v2/everything",
                    params={
                        "q": "(RBI OR \"Indian bank\" OR HDFC OR ICICI OR SBI) AND (NPA OR banking OR regulation)",
                        "language": "en",
                        "sortBy": "publishedAt",
                        "pageSize": 15,
                        "apiKey": settings.newsapi_key,
                    },
                )
                r.raise_for_status()
                payload = r.json()
                for art in payload.get("articles", []):
                    link = str(art.get("url") or "").strip()
                    title = _clean_html(str(art.get("title") or ""))
                    if not link or not title:
                        continue
                    url_hash = hashlib.sha256(link.encode("utf-8")).hexdigest()
                    if db.query(NewsArticle).filter(NewsArticle.url_hash == url_hash).first():
                        continue
                    summary = _clean_html(str(art.get("description") or title))
                    pub = _normalize_date(art.get("publishedAt"))
                    source = str((art.get("source") or {}).get("name") or "NewsAPI")
                    related_bank = match_related_bank(f"{title} {summary}", known_banks)
                    cls = classify_event_and_sentiment(title, summary)
                    db.add(
                        NewsArticle(
                            url_hash=url_hash,
                            headline=title[:480],
                            summary=summary[:1500],
                            published_at=pub,
                            source=source,
                            related_bank=related_bank,
                            event_category=cls["event_category"],
                            sentiment=cls["sentiment"],
                            sentiment_score=cls["sentiment_score"],
                            sentiment_reason=cls["sentiment_reason"],
                            article_url=link,
                        )
                    )
                    fetched_new += 1
                db.commit()
                feed_statuses.append({"url": "NewsAPI", "status": "ok"})
            except Exception as exc:
                db.rollback()
                feed_errors.append(f"NewsAPI error: {exc.__class__.__name__}")

    ok_feeds = sum(1 for f in feed_statuses if f["status"] == "ok")
    total_stored = db.query(NewsArticle).count()
    status_msg = (
        f"Connected to {ok_feeds}/{len(feed_statuses)} news source(s); {total_stored} verified articles in archive."
        if ok_feeds > 0
        else "Live news feeds could not be reached right now; showing cached verified articles only (if any)."
    )

    return {
        "live_enabled": True,
        "fetched_new": fetched_new,
        "total_stored": total_stored,
        "feed_statuses": feed_statuses,
        "feed_errors": feed_errors,
        "status_message": status_msg,
    }


def list_news(
    db: Session,
    bank_name: str | None = None,
    sentiment: str | None = None,
    event_category: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    q = db.query(NewsArticle)
    if bank_name and bank_name != "All":
        q = q.filter(NewsArticle.related_bank == bank_name)
    if sentiment and sentiment != "All":
        q = q.filter(NewsArticle.sentiment == sentiment)
    if event_category and event_category != "All":
        q = q.filter(NewsArticle.event_category == event_category)

    items = q.order_by(NewsArticle.published_at.desc(), NewsArticle.id.desc()).limit(limit).all()

    all_rows = db.query(NewsArticle).all()
    sentiment_counts = {"Positive": 0, "Neutral": 0, "Negative": 0}
    for r in all_rows:
        if r.sentiment in sentiment_counts:
            sentiment_counts[r.sentiment] += 1

    return {
        "total": len(items),
        "total_stored": len(all_rows),
        "sentiment_distribution": sentiment_counts,
        "articles": [
            {
                "id": a.id,
                "headline": a.headline,
                "summary": a.summary,
                "published_at": a.published_at,
                "source": a.source,
                "related_bank": a.related_bank,
                "event_category": a.event_category,
                "sentiment": a.sentiment,
                "sentiment_score": a.sentiment_score,
                "sentiment_reason": a.sentiment_reason,
                "article_url": a.article_url,
            }
            for a in items
        ],
    }

