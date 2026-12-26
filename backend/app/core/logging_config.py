"""Structured application logging configuration."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from backend.app.core.config import PROJECT_ROOT, get_settings


def configure_logging() -> None:
    settings = get_settings()
    logs_dir = PROJECT_ROOT / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    level = getattr(logging, settings.log_level, logging.INFO)
    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"

    root_logger = logging.getLogger()
    if root_logger.handlers:
        root_logger.setLevel(level)
        return

    logging.basicConfig(
        level=level,
        format=fmt,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(Path(logs_dir) / "finguard.log", encoding="utf-8"),
        ],
    )

