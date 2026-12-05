"""Alembic lifecycle tests isolated to temporary SQLite databases."""

from datetime import datetime
from importlib import import_module
from io import StringIO
from pathlib import Path

import pytest

pytest.importorskip("alembic")

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.autogenerate import compare_metadata
from alembic.operations import Operations
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models import Base, MonitoringHistoryRecord, ServerRecord
from migrations.safety import validate_database_url


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def make_config(connection=None, allow_test_downgrade=False) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    if connection is not None:
        config.attributes["connection"] = connection
    if allow_test_downgrade:
        config.attributes["allow_test_downgrade"] = True
    return config


@pytest.fixture
def sqlite_connection(tmp_path):
    engine = create_engine("sqlite:///{}".format(tmp_path / "migration.sqlite3"))
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    connection = engine.connect()
    try:
        yield engine, connection
    finally:
        connection.close()
        engine.dispose()


def insert_server(session: Session, server_id: str, host: str) -> None:
    session.add(ServerRecord(
        id=server_id, name=server_id, host=host, region="test", provider="test",
        operating_system="Linux", cpu_model="CPU", cpu_cores=1,
        created_at=datetime(2026, 1, 1),
        updated_at=datetime(2026, 1, 1),
        status="unknown", uptime="—", notes="", tags_json=[], cpu_percent=0,
        memory_used_gb=0, memory_total_gb=1, disk_used_gb=0, disk_total_gb=1,
        network_upload_mb_s=0, network_download_mb_s=0,
        metrics_collected_at=datetime(2026, 1, 1),
    ))


def insert_history(session: Session, server_id: str) -> None:
    session.add(MonitoringHistoryRecord(
        server_id=server_id,
        sampled_at=datetime(2026, 1, 1),
        cpu_percent=10, memory_used_gb=1, memory_total_gb=2,
        disk_used_gb=2, disk_total_gb=10,
        network_upload_mb_s=0.1, network_download_mb_s=0.2, source="agent",
    ))


def test_upgrade_repeat_downgrade_and_upgrade_again(sqlite_connection) -> None:
    engine, connection = sqlite_connection
    config = make_config(connection)

    command.upgrade(config, "head")
    command.upgrade(config, "head")
    inspector = inspect(connection)
    assert {"servers", "app_metadata", "monitoring_history", "alembic_version"}.issubset(
        set(inspector.get_table_names())
    )
    assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0002_server_sort_order"

    differences = compare_metadata(
        MigrationContext.configure(
            connection,
            opts={"include_object": lambda obj, name, kind, reflected, compare_to: not (
                kind == "table" and name == "alembic_version"
            )},
        ),
        Base.metadata,
    )
    assert differences == []

    with pytest.raises(RuntimeError, match="Downgrade is permitted only"):
        command.downgrade(config, "base")
    config.attributes["allow_test_downgrade"] = True
    command.downgrade(config, "base")
    command.downgrade(config, "base")
    remaining = set(inspect(connection).get_table_names())
    assert remaining == {"alembic_version"}
    assert connection.execute(text("SELECT COUNT(*) FROM alembic_version")).scalar_one() == 0

    command.upgrade(config, "head")
    command.upgrade(config, "head")
    assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0002_server_sort_order"
    assert {"servers", "app_metadata", "monitoring_history"}.issubset(
        set(inspect(connection).get_table_names())
    )


def test_unique_constraints_and_cascade_are_enforced(sqlite_connection) -> None:
    engine, migration_connection = sqlite_connection
    command.upgrade(make_config(migration_connection), "head")
    # The test supplied this Connection to Alembic, so the test owns its
    # transaction lifecycle. The preflight inspection autobegins a read txn.
    migration_connection.commit()
    with Session(bind=engine) as session:
        # Alembic's supplied Connection may own an outer transaction. The ORM
        # session must use a separate connection to the same temp SQLite file,
        # so a failed insert cannot roll back earlier committed setup rows.
        migration_db = migration_connection.exec_driver_sql("PRAGMA database_list").first()[2]
        session_connection = session.connection()
        session_db = session_connection.exec_driver_sql("PRAGMA database_list").first()[2]
        assert Path(migration_db).resolve() == Path(session_db).resolve()
        assert migration_connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert session_connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert migration_connection.connection.driver_connection is not session_connection.connection.driver_connection

        insert_server(session, "one", "192.0.2.1")
        insert_server(session, "two", "192.0.2.2")
        session.commit()

        session.add(ServerRecord(
            id="duplicate-name", name="one", host="192.0.2.3", region="test", provider="test",
            operating_system="Linux", cpu_model="CPU", cpu_cores=1,
            created_at=datetime(2026, 1, 1),
            updated_at=datetime(2026, 1, 1),
            status="unknown", uptime="—", notes="", tags_json=[], cpu_percent=0,
            memory_used_gb=0, memory_total_gb=1, disk_used_gb=0, disk_total_gb=1,
            network_upload_mb_s=0, network_download_mb_s=0,
            metrics_collected_at=datetime(2026, 1, 1),
        ))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        assert session.execute(text("SELECT id FROM servers ORDER BY id")).scalars().all() == ["one", "two"]

        insert_history(session, "one")
        insert_history(session, "two")
        session.commit()
        assert session.execute(text("SELECT server_id FROM monitoring_history ORDER BY server_id")).scalars().all() == ["one", "two"]
        session.execute(text("DELETE FROM servers WHERE id = 'one'"))
        session.commit()
        assert session.execute(text("SELECT COUNT(*) FROM servers")).scalar_one() == 1
        assert session.execute(text("SELECT COUNT(*) FROM monitoring_history")).scalar_one() == 1
        assert session.execute(text("SELECT server_id FROM monitoring_history")).scalar_one() == "two"


def test_nonempty_unversioned_target_is_rejected_before_version_table(sqlite_connection) -> None:
    _, connection = sqlite_connection
    connection.execute(text("CREATE TABLE preexisting_data (value TEXT NOT NULL)"))
    connection.execute(text("INSERT INTO preexisting_data (value) VALUES ('preserve-me')"))
    connection.commit()

    with pytest.raises(RuntimeError, match="not empty"):
        command.upgrade(make_config(connection), "head")

    tables = set(inspect(connection).get_table_names())
    assert tables == {"preexisting_data"}
    assert connection.execute(text("SELECT value FROM preexisting_data")).scalar_one() == "preserve-me"


def test_missing_migration_url_and_forbidden_database_are_rejected(monkeypatch) -> None:
    monkeypatch.delenv("VPS_PANEL_MIGRATION_DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="Set VPS_PANEL_MIGRATION_DATABASE_URL"):
        validate_database_url("")
    with pytest.raises(RuntimeError, match="it_delivery_practice"):
        validate_database_url("mysql+pymysql://tester@127.0.0.1/it_delivery_practice")

    with pytest.raises(RuntimeError, match="Set VPS_PANEL_MIGRATION_DATABASE_URL"):
        command.upgrade(make_config(), "head")

    monkeypatch.setenv(
        "VPS_PANEL_MIGRATION_DATABASE_URL",
        "mysql+pymysql://tester@127.0.0.1/it_delivery_practice",
    )
    with pytest.raises(RuntimeError, match="it_delivery_practice"):
        command.upgrade(make_config(), "head")


def test_initial_revision_compiles_mysql_ddl_without_connecting(monkeypatch) -> None:
    migration = import_module("migrations.versions.0001_initial_schema")
    output = StringIO()
    migration_context = MigrationContext.configure(
        dialect=mysql.dialect(),
        opts={"as_sql": True, "output_buffer": output},
    )
    monkeypatch.setattr(migration, "_assert_empty_initial_target", lambda: None)
    with Operations.context(migration_context):
        migration.upgrade()

    ddl = output.getvalue()
    assert ddl.count("ENGINE=InnoDB CHARSET=utf8mb4") == 3
    assert ddl.count("DATETIME(6)") == 4
    assert "tags_json JSON NOT NULL" in ddl
    assert "ON DELETE CASCADE" in ddl
    assert "ix_monitoring_history_server_sampled" in ddl
    assert "ALTER TABLE alembic_version ENGINE=InnoDB" in ddl
    assert "CONVERT TO CHARACTER SET utf8mb4" in ddl
