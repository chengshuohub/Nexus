"""Migration safety checks that do not require Alembic or MySQL."""

import secrets

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from migrations.safety import (
    assert_test_sqlite_downgrade,
    cleanup_mysql_test_database,
    generate_mysql_test_database_name,
    mysql_test_cleanup_allowed,
    preflight_empty_target,
    validate_database_url,
    validate_mysql_test_admin_url,
    validate_mysql_test_database_name,
)


def test_migration_url_requires_explicit_target_and_blocks_forbidden_database() -> None:
    with pytest.raises(RuntimeError, match="VPS_PANEL_MIGRATION_DATABASE_URL"):
        validate_database_url("")
    with pytest.raises(RuntimeError, match="it_delivery_practice"):
        validate_database_url(
            URL.create(
                "mysql+pymysql",
                username="u",
                host="127.0.0.1",
                database="it_delivery_practice",
            ).render_as_string(hide_password=False)
        )


def test_nonempty_sqlite_is_rejected_without_creating_alembic_version(tmp_path) -> None:
    engine = create_engine("sqlite:///{}".format(tmp_path / "nonempty.sqlite3"))
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE existing_record (value TEXT)"))
            with pytest.raises(RuntimeError, match="not empty"):
                preflight_empty_target(connection)
            table_names = set(connection.execute(text(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )).scalars())
            assert table_names == {"existing_record"}
    finally:
        engine.dispose()


def test_downgrade_requires_authorized_temp_sqlite(tmp_path) -> None:
    engine = create_engine("sqlite:///{}".format(tmp_path / "downgrade.sqlite3"))
    try:
        with engine.connect() as connection:
            with pytest.raises(RuntimeError, match="authorized test SQLite"):
                assert_test_sqlite_downgrade(connection, False)
            assert_test_sqlite_downgrade(connection, True)
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "url_factory, message",
    [
        pytest.param(lambda: "", "VPS_PANEL_MYSQL_TEST_ADMIN_URL", id="missing"),
        pytest.param(
            lambda: URL.create("sqlite").render_as_string(hide_password=False),
            "mysql\\+pymysql",
            id="wrong-driver",
        ),
        pytest.param(
            lambda: URL.create(
                "mysql+pymysql",
                username="u",
                password=secrets.token_urlsafe(12),
                host="localhost",
                port=3306,
            ).render_as_string(hide_password=False),
            "127\\.0\\.0\\.1",
            id="non-local-host",
        ),
        pytest.param(
            lambda: URL.create(
                "mysql+pymysql",
                username="u",
                password=secrets.token_urlsafe(12),
                host="127.0.0.1",
                port=3307,
            ).render_as_string(hide_password=False),
            "3306",
            id="wrong-port",
        ),
        pytest.param(
            lambda: URL.create(
                "mysql+pymysql",
                username="u",
                password=secrets.token_urlsafe(12),
                host="127.0.0.1",
                port=3306,
                database="database",
            ).render_as_string(hide_password=False),
            "must not select",
            id="named-database",
        ),
        pytest.param(
            lambda: URL.create(
                "mysql+pymysql", host="127.0.0.1", port=3306
            ).render_as_string(hide_password=False),
            "authentication",
            id="missing-username-and-password",
        ),
        pytest.param(
            lambda: URL.create(
                "mysql+pymysql", username="u", host="127.0.0.1", port=3306
            ).render_as_string(hide_password=False),
            "authentication",
            id="missing-password",
        ),
        pytest.param(
            lambda: URL.create(
                "mysql+pymysql",
                username="u",
                password=secrets.token_urlsafe(12),
                host="127.0.0.1",
                port=3306,
                query={"ssl_mode": "DISABLED"},
            ).render_as_string(hide_password=False),
            "unsupported",
            id="unsupported-option",
        ),
    ],
)
def test_mysql_test_admin_url_is_strictly_local_and_credentialed(url_factory, message: str) -> None:
    with pytest.raises(RuntimeError, match=message):
        validate_mysql_test_admin_url(url_factory())


def test_mysql_test_admin_url_accepts_valid_local_connection() -> None:
    serialized = URL.create(
        "mysql+pymysql",
        username="u",
        password=secrets.token_urlsafe(12),
        host="127.0.0.1",
        port=3306,
        query={"charset": "utf8mb4"},
    ).render_as_string(hide_password=False)
    url = validate_mysql_test_admin_url(serialized)
    assert url.host == "127.0.0.1"
    assert url.port == 3306
    assert url.database is None


def test_temporary_mysql_database_name_and_cleanup_ownership_are_strict() -> None:
    issued = generate_mysql_test_database_name()
    assert issued.startswith("vps_panel_test_")
    validate_mysql_test_database_name(issued, issued)
    assert mysql_test_cleanup_allowed(True, issued, issued) is True

    with pytest.raises(RuntimeError, match="not issued"):
        validate_mysql_test_database_name("vps_panel_test_0000000000000000", issued)
    with pytest.raises(RuntimeError, match="required format"):
        validate_mysql_test_database_name("vps_panel", "vps_panel")
    assert mysql_test_cleanup_allowed(False, issued, issued) is False

    dropped = []
    assert cleanup_mysql_test_database(False, issued, issued, dropped.append) is False
    assert dropped == []
    assert cleanup_mysql_test_database(True, issued, issued, dropped.append) is True
    assert dropped == [issued]
