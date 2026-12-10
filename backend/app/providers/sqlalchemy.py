"""SQLAlchemy persistence adapter and application-level MySQL provider."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import delete, func, select
from datetime import timezone as _tz
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db import DuplicateServerError
from backend.app.models import AppMetadataRecord, MonitoringHistoryRecord, ServerRecord, UserRecord
from backend.app.providers.base import ServerStore, StoredMonitoringSample
from backend.app.providers.persistent import PersistentVpsProvider
from backend.app.schemas import Metrics, Server


class SQLAlchemyServerProvider:
    """Low-level SQLAlchemy store, retained for existing callers and tests."""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    def _factory(self):
        """Resolve either an eager sessionmaker or a lazy factory callback."""
        if hasattr(self.session_factory, "begin"):
            return self.session_factory
        return self.session_factory()

    @staticmethod
    def _is_duplicate_key_error(error: IntegrityError) -> bool:
        original = getattr(error, "orig", error)
        args = getattr(original, "args", ())
        if args and args[0] in (1062, 23505):
            return True
        message = str(original).lower()
        return (
            "duplicate entry" in message
            or "unique constraint failed" in message
            or "duplicate key value violates unique constraint" in message
        )

    def _session(self):
        return self._factory()()

    def initialize(self, seed_servers: List[Server]) -> None:
        # Schema lifecycle belongs to Alembic. MySQL is never auto-created or seeded.
        del seed_servers

    @staticmethod
    def _database_time(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _api_time(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @classmethod
    def _to_schema(cls, row: ServerRecord) -> Server:
        return Server(
            id=row.id,
            name=row.name,
            host=row.host,
            region=row.region,
            provider=row.provider,
            operating_system=row.operating_system,
            cpu_model=row.cpu_model,
            cpu_cores=row.cpu_cores,
            created_at=cls._api_time(row.created_at),
            updated_at=cls._api_time(row.updated_at),
            status=row.status,
            uptime=row.uptime,
            notes=row.notes,
            tags=row.tags_json,
            metrics=Metrics(
                cpu_percent=float(row.cpu_percent),
                memory_used_gb=float(row.memory_used_gb),
                memory_total_gb=float(row.memory_total_gb),
                disk_used_gb=float(row.disk_used_gb),
                disk_total_gb=float(row.disk_total_gb),
                network_upload_mb_s=float(row.network_upload_mb_s),
                network_download_mb_s=float(row.network_download_mb_s),
                collected_at=cls._api_time(row.metrics_collected_at),
            ),
        )

    @classmethod
    def _from_schema(cls, server: Server, sort_order: int = 0) -> ServerRecord:
        return ServerRecord(
            id=server.id,
            name=server.name,
            host=server.host,
            region=server.region,
            provider=server.provider,
            operating_system=server.operating_system,
            cpu_model=server.cpu_model,
            cpu_cores=server.cpu_cores,
            sort_order=sort_order,
            created_at=cls._database_time(server.created_at),
            updated_at=cls._database_time(server.updated_at),
            status=server.status,
            uptime=server.uptime,
            notes=server.notes,
            tags_json=server.tags,
            cpu_percent=server.metrics.cpu_percent,
            memory_used_gb=server.metrics.memory_used_gb,
            memory_total_gb=server.metrics.memory_total_gb,
            disk_used_gb=server.metrics.disk_used_gb,
            disk_total_gb=server.metrics.disk_total_gb,
            network_upload_mb_s=server.metrics.network_upload_mb_s,
            network_download_mb_s=server.metrics.network_download_mb_s,
            metrics_collected_at=cls._database_time(server.metrics.collected_at),
        )

    def list_servers(self) -> List[Server]:
        with self._session() as session:  # type: Session
            rows = session.scalars(
                select(ServerRecord).order_by(ServerRecord.sort_order, ServerRecord.id)
            ).all()
            return [self._to_schema(row) for row in rows]

    def get_server(self, server_id: str) -> Optional[Server]:
        with self._session() as session:  # type: Session
            row = session.get(ServerRecord, server_id)
            return self._to_schema(row) if row is not None else None

    def insert_server(self, server: Server) -> Server:
        try:
            with self._factory().begin() as session:
                next_order = session.scalar(select(func.max(ServerRecord.sort_order)))
                next_order = -1 if next_order is None else next_order
                session.add(self._from_schema(server, next_order + 1))
            return server
        except IntegrityError as error:
            raise DuplicateServerError from error

    def update_server(self, server: Server) -> Optional[Server]:
        try:
            with self._factory().begin() as session:
                row = session.get(ServerRecord, server.id)
                if row is None:
                    return None
                replacement = self._from_schema(server, row.sort_order)
                for key, value in replacement.__dict__.items():
                    if key not in ("_sa_instance_state", "id", "sort_order"):
                        setattr(row, key, value)
            return server
        except IntegrityError as error:
            if self._is_duplicate_key_error(error):
                raise DuplicateServerError from error
            raise

    def delete_server(self, server_id: str) -> bool:
        with self._factory().begin() as session:
            row = session.get(ServerRecord, server_id)
            if row is None:
                return False
            session.delete(row)
            return True

    def get_metadata(self, key: str) -> Optional[str]:
        with self._session() as session:
            row = session.get(AppMetadataRecord, key)
            return row.value if row is not None else None

    def set_metadata(self, key: str, value: str) -> None:
        with self._factory().begin() as session:
            row = session.get(AppMetadataRecord, key)
            if row is None:
                session.add(AppMetadataRecord(key=key, value=value))
            else:
                row.value = value

    def delete_metadata(self, key: str) -> None:
        with self._factory().begin() as session:
            row = session.get(AppMetadataRecord, key)
            if row is not None:
                session.delete(row)

    def prune_history(self, before: datetime) -> int:
        with self._factory().begin() as session:
            result = session.execute(
                delete(MonitoringHistoryRecord).where(
                    MonitoringHistoryRecord.sampled_at < self._database_time(before)
                )
            )
            return result.rowcount or 0

    def insert_history(self, sample: StoredMonitoringSample) -> None:
        metrics = sample.metrics
        with self._factory().begin() as session:
            session.add(MonitoringHistoryRecord(
                server_id=sample.server_id,
                sampled_at=self._database_time(sample.sampled_at),
                cpu_percent=metrics.cpu_percent,
                memory_used_gb=metrics.memory_used_gb,
                memory_total_gb=metrics.memory_total_gb,
                disk_used_gb=metrics.disk_used_gb,
                disk_total_gb=metrics.disk_total_gb,
                network_upload_mb_s=metrics.network_upload_mb_s,
                network_download_mb_s=metrics.network_download_mb_s,
                source=sample.source,
            ))

    def list_history(
        self, server_id: str, start_at: datetime, end_at: datetime
    ) -> List[StoredMonitoringSample]:
        with self._session() as session:
            rows = session.scalars(
                select(MonitoringHistoryRecord)
                .where(
                    MonitoringHistoryRecord.server_id == server_id,
                    MonitoringHistoryRecord.sampled_at >= self._database_time(start_at),
                    MonitoringHistoryRecord.sampled_at <= self._database_time(end_at),
                )
                .order_by(MonitoringHistoryRecord.sampled_at, MonitoringHistoryRecord.id)
            ).all()
            samples = []
            for row in rows:
                sampled_at = self._api_time(row.sampled_at)
                samples.append(StoredMonitoringSample(
                    server_id=row.server_id,
                    sampled_at=sampled_at,
                    metrics=Metrics(
                        cpu_percent=float(row.cpu_percent),
                        memory_used_gb=float(row.memory_used_gb),
                        memory_total_gb=float(row.memory_total_gb),
                        disk_used_gb=float(row.disk_used_gb),
                        disk_total_gb=float(row.disk_total_gb),
                        network_upload_mb_s=float(row.network_upload_mb_s),
                        network_download_mb_s=float(row.network_download_mb_s),
                        collected_at=sampled_at,
                    ),
                    source=row.source,
                ))
            return samples


    # -- users ------------------------------------------------------------
    @staticmethod
    def _to_user(row) -> dict:
        return {
            "id": row.id, "username": row.username,
            "password_hash": row.password_hash, "role": row.role,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }

    def create_user(self, username: str, password_hash: str, role: str):
        try:
            with self._factory().begin() as session:
                row = UserRecord(
                    username=username, password_hash=password_hash, role=role,
                    created_at=datetime.now(_tz.utc).replace(tzinfo=None),
                )
                session.add(row)
                session.flush()
                return self._to_user(row)
        except IntegrityError:
            return None

    def get_user_by_username(self, username: str):
        with self._session() as session:
            row = session.scalar(select(UserRecord).where(UserRecord.username == username))
            return self._to_user(row) if row else None

    def get_user_by_id(self, user_id: int):
        with self._session() as session:
            row = session.get(UserRecord, user_id)
            return self._to_user(row) if row else None

    def list_users(self) -> list:
        with self._session() as session:
            rows = session.scalars(select(UserRecord).order_by(UserRecord.id)).all()
            return [self._to_user(row) for row in rows]

    def set_user_role(self, user_id: int, role: str) -> bool:
        with self._factory().begin() as session:
            row = session.get(UserRecord, user_id)
            if row is None:
                return False
            row.role = role
            return True

    def set_user_password(self, user_id: int, password_hash: str) -> bool:
        with self._factory().begin() as session:
            row = session.get(UserRecord, user_id)
            if row is None:
                return False
            row.password_hash = password_hash
            return True

    def delete_user(self, user_id: int) -> bool:
        with self._factory().begin() as session:
            row = session.get(UserRecord, user_id)
            if row is None:
                return False
            session.delete(row)
            return True

    def count_users(self) -> int:
        with self._session() as session:
            return session.scalar(select(func.count()).select_from(UserRecord)) or 0


class SQLAlchemyVpsProvider(PersistentVpsProvider):
    """Application Provider backed by the configured SQLAlchemy database."""

    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory
        self.store: ServerStore = SQLAlchemyServerProvider(session_factory)
        super().__init__(self.store)
