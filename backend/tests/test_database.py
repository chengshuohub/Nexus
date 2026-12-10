"""SQLAlchemy database foundation tests (isolated from MySQL)."""

import pytest
import sqlite3

sqlalchemy = pytest.importorskip("sqlalchemy")

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import sessionmaker

from backend.app import database
from backend.app.db import ServerDatabase
from backend.app.models import AppMetadataRecord, Base, MonitoringHistoryRecord, ServerRecord


def test_engine_is_lazy_until_requested(monkeypatch: pytest.MonkeyPatch) -> None:
    database.dispose_engine()
    monkeypatch.delenv("VPS_PANEL_DB_PASSWORD", raising=False)
    assert database._engine is None
    with pytest.raises(RuntimeError, match="VPS_PANEL_DB_PASSWORD"):
        database.get_engine()
    assert database._engine is None


def test_url_uses_environment_values_without_manual_interpolation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VPS_PANEL_DB_USER", "test-user")
    monkeypatch.setenv("VPS_PANEL_DB_PASSWORD", "unsafe-to-print?&secret")
    monkeypatch.setenv("VPS_PANEL_DB_HOST", "127.0.0.1")
    monkeypatch.setenv("VPS_PANEL_DB_PORT", "3306")
    monkeypatch.setenv("VPS_PANEL_DB_NAME", "vps_panel_test")

    url = database.build_database_url()

    assert url.drivername == "mysql+pymysql"
    assert url.username == "test-user"
    assert url.password == "unsafe-to-print?&secret"
    assert url.database == "vps_panel_test"
    assert "unsafe-to-print" not in url.render_as_string(hide_password=True)


def test_models_create_on_temporary_sqlite_and_define_cascade(tmp_path) -> None:
    db_path = tmp_path / "models.sqlite3"
    engine = create_engine("sqlite:///{}".format(db_path))
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    try:
        Base.metadata.create_all(engine)
        inspector = inspect(engine)
        assert set(inspector.get_table_names()) == {"servers", "app_metadata", "monitoring_history", "users"}
        foreign_keys = inspector.get_foreign_keys("monitoring_history")
        assert foreign_keys[0]["options"]["ondelete"] == "CASCADE"
        assert any(
            index["name"] == "ix_monitoring_history_server_sampled"
            for index in inspector.get_indexes("monitoring_history")
        )
        assert AppMetadataRecord.__table__.primary_key.columns.keys() == ["key"]
        assert ServerRecord.__table__.c.name.unique
        assert ServerRecord.__table__.c.host.unique
    finally:
        engine.dispose()


def test_history_rows_cascade_with_only_their_server(tmp_path) -> None:
    from datetime import datetime, timezone

    engine = create_engine("sqlite:///{}".format(tmp_path / "cascade.sqlite3"))
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        Base.metadata.create_all(engine)
        now = datetime.now(timezone.utc)
        def server_row(server_id: str) -> ServerRecord:
            return ServerRecord(
                id=server_id, name=server_id, host="192.0.2." + ("1" if server_id == "one" else "2"),
                region="test", provider="test", operating_system="test", cpu_model="test",
                cpu_cores=1, created_at=now, updated_at=now, status="unknown", uptime="—",
                notes="", tags_json=[], cpu_percent=0, memory_used_gb=0, memory_total_gb=1,
                disk_used_gb=0, disk_total_gb=1, network_upload_mb_s=0,
                network_download_mb_s=0, metrics_collected_at=now,
            )

        with factory.begin() as session:
            first, second = server_row("one"), server_row("two")
            session.add_all([first, second])
            session.flush()
            session.add_all([
                MonitoringHistoryRecord(
                    server_id="one", sampled_at=now, cpu_percent=0, memory_used_gb=0,
                    memory_total_gb=1, disk_used_gb=0, disk_total_gb=1,
                    network_upload_mb_s=0, network_download_mb_s=0, source="agent",
                ),
                MonitoringHistoryRecord(
                    server_id="two", sampled_at=now, cpu_percent=0, memory_used_gb=0,
                    memory_total_gb=1, disk_used_gb=0, disk_total_gb=1,
                    network_upload_mb_s=0, network_download_mb_s=0, source="agent",
                ),
            ])

        with factory.begin() as session:
            session.delete(session.get(ServerRecord, "one"))
        with factory() as session:
            assert session.query(ServerRecord).count() == 1
            assert session.query(MonitoringHistoryRecord).count() == 1
            assert session.query(MonitoringHistoryRecord).one().server_id == "two"
    finally:
        engine.dispose()


def test_sqlite_initialize_adds_storage_without_replacing_existing_rows(tmp_path) -> None:
    path = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(str(path))
    try:
        connection.execute(
            "CREATE TABLE servers (id TEXT PRIMARY KEY, name TEXT, host TEXT)"
        )
        connection.execute(
            "INSERT INTO servers (id, name, host) VALUES (?, ?, ?)",
            ("existing-id", "existing-server", "192.0.2.40"),
        )
        connection.commit()
    finally:
        connection.close()

    ServerDatabase(path).initialize([])
    db = ServerDatabase(path)
    connection = db._connect()
    try:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(servers)")}
        assert "sort_order" in columns
        row = connection.execute(
            "SELECT id, name, host, sort_order FROM servers"
        ).fetchone()
        assert tuple(row) == ("existing-id", "existing-server", "192.0.2.40", 1)
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert "monitoring_history" in tables
    finally:
        connection.close()
