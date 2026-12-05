"""Lazy SQLAlchemy engine and session management for future MySQL access.

This module deliberately does not connect to a database when imported. The
current FastAPI application continues to use its SQLite provider.
"""

import os
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


def build_database_url():
    """Build a MySQL URL from environment variables without logging secrets."""
    required = ("VPS_PANEL_DB_USER", "VPS_PANEL_DB_PASSWORD")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Missing required database environment variables: {}".format(", ".join(missing)))

    return URL.create(
        drivername="mysql+pymysql",
        username=os.environ["VPS_PANEL_DB_USER"],
        password=os.environ["VPS_PANEL_DB_PASSWORD"],
        host=os.environ.get("VPS_PANEL_DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("VPS_PANEL_DB_PORT", "3306")),
        database=os.environ.get("VPS_PANEL_DB_NAME", "vps_panel"),
        query={"charset": "utf8mb4"},
    )


def make_engine(url=None, **engine_options):
    """Create an engine explicitly; useful for isolated tests and tooling."""
    options = {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_recycle": 1800,
        "pool_pre_ping": True,
        "pool_timeout": 30,
        "hide_parameters": True,
    }
    options.update(engine_options)
    return create_engine(url or build_database_url(), **options)


def get_engine() -> Engine:
    """Return the process-wide engine, creating it only on first use."""
    global _engine
    if _engine is None:
        _engine = make_engine()
    return _engine


def get_session_factory() -> sessionmaker:
    """Return the shared session factory, initialized lazily."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _session_factory


@contextmanager
def session_scope() -> Iterator[Session]:
    """Yield a session in a transaction and always close it."""
    session = get_session_factory()()
    try:
        with session.begin():
            yield session
    finally:
        session.close()


def dispose_engine() -> None:
    """Dispose the lazy engine, primarily for orderly shutdown and tests."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
