"""Provider interface for VPS inventory and metrics."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Protocol

from backend.app.schemas import HistoryResponse, Metrics, Server, ServerInput


class VpsProvider(ABC):
    """Read-only source of server inventory and metrics."""

    @abstractmethod
    def list_servers(self) -> List[Server]:
        """Return the known servers."""

    @abstractmethod
    def get_server(self, server_id: str) -> Optional[Server]:
        """Return one server, or None when it does not exist."""

    @abstractmethod
    def get_history(self, server_id: str, range_key: str) -> Optional[HistoryResponse]:
        """Return deterministic mock metrics for the requested time range."""


@dataclass(frozen=True)
class StoredMonitoringSample:
    """One persisted resource sample, retaining its origin label."""

    server_id: str
    sampled_at: datetime
    metrics: Metrics
    source: str


class ServerStore(Protocol):
    """Persistence operations shared by SQLite and SQLAlchemy adapters."""

    def initialize(self, seed_servers: List[Server]) -> None: ...
    def list_servers(self) -> List[Server]: ...
    def get_server(self, server_id: str) -> Optional[Server]: ...
    def insert_server(self, server: Server) -> Server: ...
    def update_server(self, server: Server) -> Optional[Server]: ...
    def delete_server(self, server_id: str) -> bool: ...
    def get_metadata(self, key: str) -> Optional[str]: ...
    def set_metadata(self, key: str, value: str) -> None: ...
    def delete_metadata(self, key: str) -> None: ...
    def prune_history(self, before: datetime) -> int: ...
    def insert_history(self, sample: StoredMonitoringSample) -> None: ...
    def list_history(
        self, server_id: str, start_at: datetime, end_at: datetime
    ) -> List[StoredMonitoringSample]: ...
