"""Small SQLite persistence layer using only Python's standard library."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from backend.app.providers.base import StoredMonitoringSample
from backend.app.schemas import Metrics, Server


class DuplicateServerError(Exception):
    """Raised when a server name or IP address is already registered."""


class ServerDatabase:
    """Parameterized SQLite access for server records."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def initialize(self, seed_servers: Iterable[Server]) -> None:
        if self._initialized:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS servers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    host TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    region TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    operating_system TEXT NOT NULL,
                    cpu_model TEXT NOT NULL,
                    cpu_cores INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    uptime TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL,
                    cpu_percent REAL NOT NULL,
                    memory_used_gb REAL NOT NULL,
                    memory_total_gb REAL NOT NULL,
                    disk_used_gb REAL NOT NULL,
                    disk_total_gb REAL NOT NULL,
                    network_upload_mb_s REAL NOT NULL,
                    network_download_mb_s REAL NOT NULL,
                    metrics_collected_at TEXT NOT NULL,
                    sort_order INTEGER NOT NULL DEFAULT 0
                )"""
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(servers)").fetchall()
            }
            if "sort_order" not in columns:
                connection.execute(
                    "ALTER TABLE servers ADD COLUMN sort_order INTEGER NOT NULL DEFAULT 0"
                )
                connection.execute("UPDATE servers SET sort_order = rowid")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS app_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS monitoring_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    server_id TEXT NOT NULL,
                    sampled_at TEXT NOT NULL,
                    cpu_percent REAL NOT NULL,
                    memory_used_gb REAL NOT NULL,
                    memory_total_gb REAL NOT NULL,
                    disk_used_gb REAL NOT NULL,
                    disk_total_gb REAL NOT NULL,
                    network_upload_mb_s REAL NOT NULL,
                    network_download_mb_s REAL NOT NULL,
                    source TEXT NOT NULL,
                    FOREIGN KEY (server_id) REFERENCES servers(id) ON DELETE CASCADE
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'viewer',
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_monitoring_history_server_sampled "
                "ON monitoring_history (server_id, sampled_at)"
            )
            connection.commit()
            connection.execute("BEGIN IMMEDIATE")
            seed_marker = connection.execute(
                "SELECT value FROM app_metadata WHERE key = ?", ("demo_servers_seeded",)
            ).fetchone()
            if seed_marker is None:
                count = connection.execute("SELECT COUNT(*) FROM servers").fetchone()[0]
                if count == 0:
                    for server in seed_servers:
                        self._insert(connection, server)
                connection.execute(
                    "INSERT INTO app_metadata (key, value) VALUES (?, ?)",
                    ("demo_servers_seeded", "1"),
                )
            connection.commit()
            self._initialized = True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _values(server: Server) -> tuple:
        metrics = server.metrics
        return (
            server.id, server.name, server.host, server.region, server.provider,
            server.operating_system, server.cpu_model, server.cpu_cores,
            server.created_at.isoformat(), server.updated_at.isoformat(), server.status,
            server.uptime, server.notes, json.dumps(server.tags, ensure_ascii=False),
            metrics.cpu_percent, metrics.memory_used_gb, metrics.memory_total_gb,
            metrics.disk_used_gb, metrics.disk_total_gb,
            metrics.network_upload_mb_s, metrics.network_download_mb_s,
            metrics.collected_at.isoformat(),
        )

    @classmethod
    def _insert(cls, connection: sqlite3.Connection, server: Server) -> None:
        next_order = connection.execute(
            "SELECT COALESCE(MAX(sort_order) + 1, 0) FROM servers"
        ).fetchone()[0]
        connection.execute(
            """INSERT INTO servers (
                id, name, host, region, provider, operating_system, cpu_model,
                cpu_cores, created_at, updated_at, status, uptime, notes, tags_json,
                cpu_percent, memory_used_gb, memory_total_gb, disk_used_gb,
                disk_total_gb, network_upload_mb_s, network_download_mb_s,
                metrics_collected_at, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            cls._values(server) + (next_order,),
        )

    @staticmethod
    def _parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value)

    @classmethod
    def _to_server(cls, row: sqlite3.Row) -> Server:
        metrics = Metrics(
            cpu_percent=row["cpu_percent"],
            memory_used_gb=row["memory_used_gb"],
            memory_total_gb=row["memory_total_gb"],
            disk_used_gb=row["disk_used_gb"],
            disk_total_gb=row["disk_total_gb"],
            network_upload_mb_s=row["network_upload_mb_s"],
            network_download_mb_s=row["network_download_mb_s"],
            collected_at=cls._parse_time(row["metrics_collected_at"]),
        )
        return Server(
            id=row["id"], name=row["name"], host=row["host"], region=row["region"],
            provider=row["provider"], operating_system=row["operating_system"],
            cpu_model=row["cpu_model"], cpu_cores=row["cpu_cores"],
            created_at=cls._parse_time(row["created_at"]),
            updated_at=cls._parse_time(row["updated_at"]), notes=row["notes"],
            status=row["status"], uptime=row["uptime"],
            tags=json.loads(row["tags_json"]), metrics=metrics,
        )

    def list_servers(self) -> list[Server]:
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT * FROM servers ORDER BY sort_order, rowid"
            ).fetchall()
            return [self._to_server(row) for row in rows]
        finally:
            connection.close()

    def get_server(self, server_id: str) -> Optional[Server]:
        connection = self._connect()
        try:
            row = connection.execute("SELECT * FROM servers WHERE id = ?", (server_id,)).fetchone()
            return self._to_server(row) if row is not None else None
        finally:
            connection.close()

    def insert_server(self, server: Server) -> Server:
        connection = self._connect()
        try:
            with connection:
                self._insert(connection, server)
            return server
        except sqlite3.IntegrityError as error:
            raise DuplicateServerError from error
        finally:
            connection.close()

    def update_server(self, server: Server) -> Optional[Server]:
        values = self._values(server)
        mutable_values = values[1:] + (server.id,)
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute(
                    """UPDATE servers SET
                        name = ?, host = ?, region = ?, provider = ?,
                        operating_system = ?, cpu_model = ?, cpu_cores = ?,
                        created_at = ?, updated_at = ?, status = ?, uptime = ?,
                        notes = ?, tags_json = ?, cpu_percent = ?,
                        memory_used_gb = ?, memory_total_gb = ?, disk_used_gb = ?,
                        disk_total_gb = ?, network_upload_mb_s = ?,
                        network_download_mb_s = ?, metrics_collected_at = ?
                    WHERE id = ?""",
                    mutable_values,
                )
                if cursor.rowcount == 0:
                    return None
            return server
        except sqlite3.IntegrityError as error:
            raise DuplicateServerError from error
        finally:
            connection.close()

    def delete_server(self, server_id: str) -> bool:
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute("DELETE FROM servers WHERE id = ?", (server_id,))
                return cursor.rowcount == 1
        finally:
            connection.close()

    def get_metadata(self, key: str) -> Optional[str]:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT value FROM app_metadata WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row is not None else None
        finally:
            connection.close()

    def set_metadata(self, key: str, value: str) -> None:
        connection = self._connect()
        try:
            with connection:
                connection.execute(
                    "INSERT INTO app_metadata (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, value),
                )
        finally:
            connection.close()

    def delete_metadata(self, key: str) -> None:
        connection = self._connect()
        try:
            with connection:
                connection.execute("DELETE FROM app_metadata WHERE key = ?", (key,))
        finally:
            connection.close()

    def prune_history(self, before: datetime) -> int:
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute(
                    "DELETE FROM monitoring_history WHERE sampled_at < ?",
                    (before.isoformat(),),
                )
                return cursor.rowcount
        finally:
            connection.close()

    def insert_history(self, sample: StoredMonitoringSample) -> None:
        metrics = sample.metrics
        connection = self._connect()
        try:
            with connection:
                connection.execute(
                    """INSERT INTO monitoring_history (
                        server_id, sampled_at, cpu_percent, memory_used_gb,
                        memory_total_gb, disk_used_gb, disk_total_gb,
                        network_upload_mb_s, network_download_mb_s, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        sample.server_id, sample.sampled_at.isoformat(), metrics.cpu_percent,
                        metrics.memory_used_gb, metrics.memory_total_gb, metrics.disk_used_gb,
                        metrics.disk_total_gb, metrics.network_upload_mb_s,
                        metrics.network_download_mb_s, sample.source,
                    ),
                )
        finally:
            connection.close()

    def list_history(
        self, server_id: str, start_at: datetime, end_at: datetime
    ) -> list[StoredMonitoringSample]:
        connection = self._connect()
        try:
            rows = connection.execute(
                """SELECT * FROM monitoring_history
                   WHERE server_id = ? AND sampled_at >= ? AND sampled_at <= ?
                   ORDER BY sampled_at, id""",
                (server_id, start_at.isoformat(), end_at.isoformat()),
            ).fetchall()
            samples = []
            for row in rows:
                sampled_at = self._parse_time(row["sampled_at"])
                samples.append(StoredMonitoringSample(
                    server_id=row["server_id"],
                    sampled_at=sampled_at,
                    metrics=Metrics(
                        cpu_percent=row["cpu_percent"],
                        memory_used_gb=row["memory_used_gb"],
                        memory_total_gb=row["memory_total_gb"],
                        disk_used_gb=row["disk_used_gb"],
                        disk_total_gb=row["disk_total_gb"],
                        network_upload_mb_s=row["network_upload_mb_s"],
                        network_download_mb_s=row["network_download_mb_s"],
                        collected_at=sampled_at,
                    ),
                    source=row["source"],
                ))
            return samples
        finally:
            connection.close()


    # -- users ------------------------------------------------------------
    @staticmethod
    def _to_user(row) -> dict:
        return {
            "id": row["id"], "username": row["username"],
            "password_hash": row["password_hash"], "role": row["role"],
            "created_at": row["created_at"],
        }

    def create_user(self, username: str, password_hash: str, role: str):
        from datetime import timezone
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                    (username, password_hash, role, datetime.now(timezone.utc).isoformat()),
                )
                user_id = cursor.lastrowid
            return self.get_user_by_id(user_id)
        except sqlite3.IntegrityError:
            return None
        finally:
            connection.close()

    def get_user_by_username(self, username: str):
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            return self._to_user(row) if row else None
        finally:
            connection.close()

    def get_user_by_id(self, user_id: int):
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return self._to_user(row) if row else None
        finally:
            connection.close()

    def list_users(self) -> list:
        connection = self._connect()
        try:
            rows = connection.execute("SELECT * FROM users ORDER BY id").fetchall()
            return [self._to_user(row) for row in rows]
        finally:
            connection.close()

    def set_user_role(self, user_id: int, role: str) -> bool:
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute(
                    "UPDATE users SET role = ? WHERE id = ?", (role, user_id)
                )
                return cursor.rowcount == 1
        finally:
            connection.close()

    def set_user_password(self, user_id: int, password_hash: str) -> bool:
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (password_hash, user_id),
                )
                return cursor.rowcount == 1
        finally:
            connection.close()

    def delete_user(self, user_id: int) -> bool:
        connection = self._connect()
        try:
            with connection:
                cursor = connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
                return cursor.rowcount == 1
        finally:
            connection.close()

    def count_users(self) -> int:
        connection = self._connect()
        try:
            return connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        finally:
            connection.close()
