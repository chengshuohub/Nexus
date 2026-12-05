"""Isolated MySQL migration integration tests.

These tests run only when VPS_PANEL_MYSQL_TEST_ADMIN_URL is explicitly set.
The regular pytest suite excludes this directory.
"""

import os
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.dialects import mysql
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from backend.app.models import Base, MonitoringHistoryRecord, ServerRecord
from backend.app.providers.sqlalchemy import SQLAlchemyVpsProvider
from migrations.safety import (
    MYSQL_TEST_ADMIN_URL_ENV,
    cleanup_mysql_test_database,
    generate_mysql_test_database_name,
    validate_mysql_test_admin_url,
    validate_mysql_test_database_name,
)
from backend.app.schemas import Metrics, ServerInput


PROJECT_ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(
    not bool(os.environ.get(MYSQL_TEST_ADMIN_URL_ENV)),
    reason="VPS_PANEL_MYSQL_TEST_ADMIN_URL is not configured",
)


class TemporaryMySQLDatabase:
    """Track one randomly named database issued by this test run."""

    def __init__(self, admin_url: URL, name: str, server_version: str) -> None:
        self.admin_url = admin_url
        self.name = name
        self.issued_name = name
        self.server_version = server_version
        self.database_url = admin_url.set(database=name)
        self.created = False


def _admin_engine(url: URL):
    return create_engine(url, poolclass=NullPool, hide_parameters=True)


def _quoted_database(name: str, issued_name: str) -> str:
    validate_mysql_test_database_name(name, issued_name)
    return mysql.dialect().identifier_preparer.quote(name)


def _database_exists(admin_url: URL, name: str) -> bool:
    engine = _admin_engine(admin_url)
    try:
        with engine.connect() as connection:
            count = connection.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA "
                    "WHERE SCHEMA_NAME = :name"
                ),
                {"name": name},
            ).scalar_one()
            return count == 1
    finally:
        engine.dispose()


def _create_temporary_database(admin_url: URL) -> TemporaryMySQLDatabase:
    name = generate_mysql_test_database_name()
    quoted = _quoted_database(name, name)
    engine = _admin_engine(admin_url)
    try:
        with engine.begin() as connection:
            server_version = connection.execute(text("SELECT VERSION()")).scalar_one()
            if not str(server_version).startswith("8.0.46"):
                raise RuntimeError("MySQL integration tests require MySQL 8.0.46.")
            connection.exec_driver_sql(
                "CREATE DATABASE {} CHARACTER SET utf8mb4 "
                "COLLATE utf8mb4_0900_ai_ci".format(quoted)
            )
    finally:
        engine.dispose()
    temporary = TemporaryMySQLDatabase(admin_url, name, str(server_version))
    temporary.created = True
    return temporary


def _drop_temporary_database(admin_url: URL, name: str, issued_name: str) -> None:
    quoted = _quoted_database(name, issued_name)
    engine = _admin_engine(admin_url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP DATABASE {}".format(quoted))
    finally:
        engine.dispose()


@pytest.fixture
def mysql_database() -> Iterator[TemporaryMySQLDatabase]:
    admin_url = validate_mysql_test_admin_url(os.environ.get(MYSQL_TEST_ADMIN_URL_ENV, ""))
    temporary = _create_temporary_database(admin_url)
    try:
        yield temporary
    finally:
        cleaned = cleanup_mysql_test_database(
            temporary.created,
            temporary.name,
            temporary.issued_name,
            lambda name: _drop_temporary_database(admin_url, name, temporary.issued_name),
        )
        assert cleaned is True
        temporary.created = False
        assert _database_exists(admin_url, temporary.name) is False


def _migration_config() -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    return config


def _set_migration_url(monkeypatch: pytest.MonkeyPatch, database_url: URL) -> None:
    monkeypatch.setenv(
        "VPS_PANEL_MIGRATION_DATABASE_URL",
        database_url.render_as_string(hide_password=False),
    )


def _insert_server(session: Session, server_id: str, host: str) -> None:
    now = datetime(2026, 1, 1)
    session.add(
        ServerRecord(
            id=server_id,
            name=server_id,
            host=host,
            region="test",
            provider="test",
            operating_system="Linux",
            cpu_model="Test CPU",
            cpu_cores=1,
            created_at=now,
            updated_at=now,
            status="unknown",
            uptime="-",
            notes="",
            tags_json=[],
            cpu_percent=0,
            memory_used_gb=0,
            memory_total_gb=1,
            disk_used_gb=0,
            disk_total_gb=1,
            network_upload_mb_s=0,
            network_download_mb_s=0,
            metrics_collected_at=now,
        )
    )


def _insert_history(session: Session, server_id: str) -> None:
    now = datetime(2026, 1, 1)
    session.add(
        MonitoringHistoryRecord(
            server_id=server_id,
            sampled_at=now,
            cpu_percent=10,
            memory_used_gb=1,
            memory_total_gb=2,
            disk_used_gb=2,
            disk_total_gb=10,
            network_upload_mb_s=0.1,
            network_download_mb_s=0.2,
            source="agent",
        )
    )


def test_mysql_schema_upgrade_idempotency_and_cascade(
    mysql_database: TemporaryMySQLDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_migration_url(monkeypatch, mysql_database.database_url)
    config = _migration_config()
    command.upgrade(config, "head")

    # Verify the migration revision was committed before the idempotency run.
    # MySQL DDL auto-commits, so this catches a missing commit of Alembic's
    # version-table DML rather than weakening the empty-target guard.
    engine = create_engine(mysql_database.database_url, poolclass=NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one() == "0002_server_sort_order"
    finally:
        engine.dispose()

    command.upgrade(config, "head")

    engine = create_engine(mysql_database.database_url, poolclass=NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            inspector = inspect(connection)
            tables = set(inspector.get_table_names())
            assert tables == {
                "servers",
                "app_metadata",
                "monitoring_history",
                "alembic_version",
            }
            assert {
                column["name"] for column in inspector.get_columns("servers")
            } == {
                "id",
                "name",
                "host",
                "region",
                "provider",
                "operating_system",
                "cpu_model",
                "cpu_cores",
                "sort_order",
                "created_at",
                "updated_at",
                "status",
                "uptime",
                "notes",
                "tags_json",
                "cpu_percent",
                "memory_used_gb",
                "memory_total_gb",
                "disk_used_gb",
                "disk_total_gb",
                "network_upload_mb_s",
                "network_download_mb_s",
                "metrics_collected_at",
            }
            assert {
                column["name"] for column in inspector.get_columns("monitoring_history")
            } == {
                "id",
                "server_id",
                "sampled_at",
                "cpu_percent",
                "memory_used_gb",
                "memory_total_gb",
                "disk_used_gb",
                "disk_total_gb",
                "network_upload_mb_s",
                "network_download_mb_s",
                "source",
            }
            assert tuple(inspector.get_pk_constraint("servers")["constrained_columns"]) == ("id",)
            assert tuple(inspector.get_pk_constraint("app_metadata")["constrained_columns"]) == ("key",)
            assert tuple(
                inspector.get_pk_constraint("monitoring_history")["constrained_columns"]
            ) == ("id",)

            unique_sets = {
                tuple(constraint["column_names"])
                for constraint in inspector.get_unique_constraints("servers")
            }
            assert ("name",) in unique_sets
            assert ("host",) in unique_sets
            assert any(
                index["name"] == "ix_monitoring_history_server_sampled"
                and tuple(index["column_names"]) == ("server_id", "sampled_at")
                for index in inspector.get_indexes("monitoring_history")
            )
            foreign_keys = inspector.get_foreign_keys("monitoring_history")
            assert len(foreign_keys) == 1
            assert tuple(foreign_keys[0]["constrained_columns"]) == ("server_id",)
            assert foreign_keys[0]["referred_table"] == "servers"
            assert foreign_keys[0]["options"].get("ondelete", "").upper() == "CASCADE"

            table_details = connection.execute(
                text(
                    "SELECT TABLE_NAME, ENGINE, TABLE_COLLATION "
                    "FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = :schema "
                    "ORDER BY TABLE_NAME"
                ),
                {"schema": mysql_database.name},
            ).all()
            assert len(table_details) == 4
            assert all(row[1] == "InnoDB" for row in table_details)
            assert all(str(row[2]).startswith("utf8mb4_") for row in table_details)

            datetime_columns = connection.execute(
                text(
                    "SELECT TABLE_NAME, COLUMN_NAME, DATETIME_PRECISION "
                    "FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = :schema "
                    "AND DATA_TYPE = 'datetime'"
                ),
                {"schema": mysql_database.name},
            ).all()
            assert len(datetime_columns) == 4
            assert all(int(row[2]) == 6 for row in datetime_columns)

            json_columns = connection.execute(
                text(
                    "SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = :schema AND TABLE_NAME = 'servers' "
                    "AND COLUMN_NAME = 'tags_json'"
                ),
                {"schema": mysql_database.name},
            ).scalar_one()
            assert json_columns == "json"

            differences = compare_metadata(
                MigrationContext.configure(
                    connection,
                    opts={
                        "compare_type": True,
                        "include_object": lambda object_, name, type_, reflected, compare_to: not (
                            type_ == "table" and name == "alembic_version"
                        ),
                    },
                ),
                Base.metadata,
            )
            assert differences == []
            assert connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one() == "0002_server_sort_order"

        with Session(engine) as session:
            _insert_server(session, "one", "192.0.2.1")
            _insert_server(session, "two", "192.0.2.2")
            session.commit()

            _insert_server(session, "duplicate-name", "192.0.2.3")
            session.flush()
            duplicate = session.get(ServerRecord, "duplicate-name")
            duplicate.name = "one"
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
            assert session.execute(
                text("SELECT id FROM servers ORDER BY id")
            ).scalars().all() == ["one", "two"]

            _insert_history(session, "one")
            _insert_history(session, "two")
            session.commit()
            assert session.execute(
                text("SELECT server_id FROM monitoring_history ORDER BY server_id")
            ).scalars().all() == ["one", "two"]

            session.execute(text("DELETE FROM servers WHERE id = 'one'"))
            session.commit()
            assert session.execute(text("SELECT COUNT(*) FROM servers")).scalar_one() == 1
            assert session.execute(
                text("SELECT COUNT(*) FROM monitoring_history")
            ).scalar_one() == 1
            assert session.execute(
                text("SELECT server_id FROM monitoring_history")
            ).scalar_one() == "two"
    finally:
        engine.dispose()


def test_mysql_partial_ddl_failure_stops_before_retry(
    mysql_database: TemporaryMySQLDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripts = tmp_path / "partial_migrations"
    versions = scripts / "versions"
    versions.mkdir(parents=True)
    (scripts / "env.py").write_text(
        textwrap.dedent(
            """
            from alembic import context

            config = context.config
            connection = config.attributes.get("connection")
            if connection is None:
                raise RuntimeError("A pre-opened test connection is required.")
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
            """
        ),
        encoding="utf-8",
    )
    (versions / "0001_partial.py").write_text(
        textwrap.dedent(
            '''
            """Inject a failure after one committed MySQL DDL statement."""
            import sqlalchemy as sa
            from alembic import op

            revision = "0001_partial"
            down_revision = None
            branch_labels = None
            depends_on = None

            def upgrade():
                op.create_table(
                    "partial_marker",
                    sa.Column("id", sa.Integer(), primary_key=True),
                )
                raise RuntimeError("injected MySQL DDL failure")

            def downgrade():
                op.drop_table("partial_marker")
            '''
        ),
        encoding="utf-8",
    )

    failure_config = Config()
    failure_config.set_main_option("script_location", str(scripts))
    failure_engine = create_engine(
        mysql_database.database_url,
        poolclass=NullPool,
        hide_parameters=True,
    )
    failure_connection = failure_engine.connect()
    failure_config.attributes["connection"] = failure_connection
    try:
        with pytest.raises(RuntimeError, match="injected MySQL DDL failure"):
            command.upgrade(failure_config, "head")
    finally:
        failure_connection.close()
        failure_engine.dispose()

    engine = create_engine(mysql_database.database_url, poolclass=NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())
            assert "partial_marker" in tables
            assert "alembic_version" in tables
            assert "servers" not in tables
            assert connection.execute(
                text("SELECT COUNT(*) FROM alembic_version")
            ).scalar_one() == 0
    finally:
        engine.dispose()

    _set_migration_url(monkeypatch, mysql_database.database_url)
    with pytest.raises(RuntimeError, match="unversioned objects"):
        command.upgrade(_migration_config(), "head")

    engine = create_engine(mysql_database.database_url, poolclass=NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())
            assert "partial_marker" in tables
            assert "servers" not in tables
    finally:
        engine.dispose()


def test_mysql_provider_contract_uses_only_the_isolated_database(
    mysql_database: TemporaryMySQLDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_migration_url(monkeypatch, mysql_database.database_url)
    command.upgrade(_migration_config(), "head")
    engine = create_engine(
        mysql_database.database_url,
        poolclass=NullPool,
        hide_parameters=True,
    )
    try:
        from sqlalchemy.orm import sessionmaker

        provider = SQLAlchemyVpsProvider(
            sessionmaker(bind=engine, expire_on_commit=False)
        )
        provider.initialize()

        def payload(name: str, host: str) -> ServerInput:
            return ServerInput(
                name=name,
                host=host,
                region="test",
                provider="integration-test",
                operating_system="Linux",
                cpu_model="test CPU",
                cpu_cores=2,
                memory_total_gb=8,
                disk_total_gb=100,
                notes="",
                tags=["test"],
            )

        first = provider.create_server(payload("mysql-z", "192.0.2.20"))
        second = provider.create_server(payload("mysql-a", "192.0.2.21"))
        assert [server.name for server in provider.list_servers()] == ["mysql-z", "mysql-a"]

        changed = provider.update_server(first.id, payload("mysql-renamed", "192.0.2.22"))
        assert changed is not None and changed.id == first.id
        provider.set_metadata("provider-test", "isolated")
        assert provider.get_metadata("provider-test") == "isolated"

        now = datetime.now()
        metrics = Metrics(
            cpu_percent=30,
            memory_used_gb=3,
            memory_total_gb=8,
            disk_used_gb=25,
            disk_total_gb=100,
            network_upload_mb_s=1,
            network_download_mb_s=2,
            collected_at=now,
        )
        assert provider.record_history(first.id, metrics, source="integration-test") is True
        history = provider.get_history(first.id, "1h")
        assert history is not None and len(history.points) == 1
        assert history.points[0].memory_percent == 37.5

        assert provider.delete_server(first.id) is True
        assert [server.id for server in provider.list_servers()] == [second.id]
        assert provider.store.list_history(first.id, now, now) == []
    finally:
        engine.dispose()
