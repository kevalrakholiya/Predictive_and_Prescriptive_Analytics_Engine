"""Database connection helpers.

The notebooks and the CLI read the warehouse location from the ``DB_URL``
environment variable (optionally from a ``.env`` file), for example::

    DB_URL=postgresql+psycopg://postgres:postgres@localhost:5432/olist_dw
"""

from __future__ import annotations

import os

from sqlalchemy import Engine, create_engine


def get_db_url(url: str | None = None) -> str:
    """Return ``url`` or the ``DB_URL`` environment variable."""
    if url:
        return url
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:  # python-dotenv is optional
        pass
    env_url = os.getenv("DB_URL")
    if not env_url:
        raise RuntimeError(
            "No database URL: pass --db-url or set DB_URL "
            "(e.g. postgresql+psycopg://user:pass@localhost:5432/olist_dw)."
        )
    return env_url


def get_engine(url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine for the warehouse."""
    return create_engine(get_db_url(url))
