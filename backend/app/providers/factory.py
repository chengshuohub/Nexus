"""Select the persistence Provider without opening a database connection."""

import os
from pathlib import Path
from typing import Optional

from backend.app import database
from backend.app.db import ServerDatabase
from backend.app.providers.mock import MockVpsProvider
from backend.app.providers.sqlalchemy import SQLAlchemyVpsProvider
from backend.app.providers.sqlite import SQLiteVpsProvider
from backend.app.providers.base import VpsProvider

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SQLITE_PATH = PROJECT_ROOT / "data" / "servers.sqlite3"
PROVIDER_ENV = "VPS_PANEL_DB_PROVIDER"


def demo_enabled() -> bool:
    return os.environ.get("VPS_PANEL_DEMO", "").strip().lower() in ("1", "true", "yes")


def build_provider(
    name: Optional[str] = None,
    sqlite_path: Optional[Path] = None,
) -> VpsProvider:
    """Build a provider; SQLite stays the default and construction is offline."""
    if name is None and not os.environ.get(PROVIDER_ENV):
        from backend.app.setup_wizard import load_config_into_env
        load_config_into_env()
    selected = (name or os.environ.get(PROVIDER_ENV, "sqlite")).strip().lower()
    if selected == "sqlite":
        seed = MockVpsProvider() if demo_enabled() or os.environ.get("VPS_PANEL_SEED_DEMO", "").strip().lower() in ("1", "true", "yes") else None
        return SQLiteVpsProvider(ServerDatabase(sqlite_path or DEFAULT_SQLITE_PATH), seed_provider=seed)
    if selected == "mysql":
        def session_factory():
            return database.get_session_factory()

        return SQLAlchemyVpsProvider(session_factory)
    raise RuntimeError("{} must be either 'sqlite' or 'mysql'.".format(PROVIDER_ENV))
