"""SQLite-backed persistent VPS provider."""

from typing import Optional

from backend.app.db import ServerDatabase
from backend.app.providers.mock import MockVpsProvider
from backend.app.providers.persistent import PersistentVpsProvider


class SQLiteVpsProvider(PersistentVpsProvider):
    """Persist VPS data in SQLite.

    Demo servers are only seeded when a seed provider is passed explicitly;
    a plain deployment starts with an empty inventory.
    """

    def __init__(
        self,
        database: ServerDatabase,
        seed_provider: Optional[MockVpsProvider] = None,
    ) -> None:
        self.database = database
        super().__init__(database, seed_provider)
