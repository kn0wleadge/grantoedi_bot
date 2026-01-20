from __future__ import annotations

import logging
import os
from logging.config import dictConfig


def setup_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()

    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                }
            },
            "root": {
                "level": level,
                "handlers": ["console"],
            },
            "loggers": {
                # aiogram
                "aiogram": {"level": level, "propagate": True},
                # SQLAlchemy (чтобы не шумел)
                "sqlalchemy.engine": {"level": "WARNING", "propagate": True},
                # httpx (чтобы не шумел)
                "httpx": {"level": "WARNING", "propagate": True},
            },
        }
    )

    logging.getLogger(__name__).info("Logging initialized (level=%s)", level)
