"""Shared migration target safety checks."""

import os
import re
import secrets
import tempfile
from typing import Callable, Optional

from sqlalchemy import Connection, inspect, text
from sqlalchemy.engine import URL

VERSION_TABLE = "alembic_version"
FORBIDDEN_DATABASE = "it_delivery_practice"
MYSQL_TEST_ADMIN_URL_ENV = "VPS_PANEL_MYSQL_TEST_ADMIN_URL"
MYSQL_TEST_DATABASE_PREFIX = "vps_panel_test_"
_MYSQL_TEST_DATABASE_PATTERN = re.compile(r"^vps_panel_test_[0-9a-f]{16}$")


def validate_mysql_test_admin_url(url_value: str) -> URL:
    """Validate a local MySQL admin URL without rendering its credentials."""
    from sqlalchemy.engine import make_url

    if not url_value:
        raise RuntimeError(
            "Set VPS_PANEL_MYSQL_TEST_ADMIN_URL explicitly; no database default is used."
        )

    url = make_url(url_value)
    if url.drivername != "mysql+pymysql":
        raise RuntimeError("MySQL integration tests require the mysql+pymysql driver.")
    if url.host != "127.0.0.1":
        raise RuntimeError("MySQL integration tests require host 127.0.0.1.")
    if url.port != 3306:
        raise RuntimeError("MySQL integration tests require port 3306.")
    if url.database not in (None, ""):
        raise RuntimeError("MySQL integration admin URL must not select a database.")
    if not url.username or not url.password:
        raise RuntimeError("MySQL integration admin URL must include authentication.")

    unsupported_query_keys = set(url.query) - {"charset"}
    if unsupported_query_keys:
        raise RuntimeError("MySQL integration admin URL contains an unsupported option.")
    if "charset" in url.query and url.query["charset"] != "utf8mb4":
        raise RuntimeError("MySQL integration admin URL charset must be utf8mb4.")
    return url


def generate_mysql_test_database_name() -> str:
    """Return a random database name reserved by this process run."""
    return MYSQL_TEST_DATABASE_PREFIX + secrets.token_hex(8)


def validate_mysql_test_database_name(name: str, issued_name: str) -> None:
    """Allow deletion only for the exact, prefixed name issued this run."""
    if not _MYSQL_TEST_DATABASE_PATTERN.fullmatch(name):
        raise RuntimeError("Temporary MySQL database name does not use the required format.")
    if name != issued_name:
        raise RuntimeError("Refusing to delete a temporary MySQL database not issued this run.")


def mysql_test_cleanup_allowed(created: bool, name: str, issued_name: str) -> bool:
    """Require successful creation and exact name ownership before cleanup."""
    if not created:
        return False
    validate_mysql_test_database_name(name, issued_name)
    return True


def cleanup_mysql_test_database(
    created: bool,
    name: str,
    issued_name: str,
    drop_callback: Callable[[str], None],
) -> bool:
    """Invoke destructive cleanup only after successful owned-name checks."""
    if not mysql_test_cleanup_allowed(created, name, issued_name):
        return False
    drop_callback(name)
    return True


def validate_database_url(url_value: str) -> URL:
    """Parse and validate a URL without rendering or logging credentials."""
    from sqlalchemy.engine import make_url

    if not url_value:
        raise RuntimeError(
            "Set VPS_PANEL_MIGRATION_DATABASE_URL explicitly; no database default is used."
        )
    url = make_url(url_value)
    if (url.database or "").casefold() == FORBIDDEN_DATABASE:
        raise RuntimeError("Migrations are forbidden for the it_delivery_practice database.")
    if not url.database and url.drivername != "sqlite":
        raise RuntimeError("Migration URL must name a target database.")
    return url


def preflight_empty_target(connection: Connection) -> None:
    """Refuse unversioned non-empty databases before Alembic creates its table."""
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    views = set(inspector.get_view_names())
    app_objects = (tables - {VERSION_TABLE}) | views

    if VERSION_TABLE not in tables:
        if app_objects:
            raise RuntimeError(
                "Migration target is not empty and has no Alembic version table; refusing to modify it."
            )
        return

    revisions = connection.execute(text("SELECT version_num FROM alembic_version")).fetchall()
    if not revisions and app_objects:
        raise RuntimeError("Migration target contains unversioned objects; refusing to modify it.")


def assert_test_sqlite_downgrade(connection: Connection, authorized: Optional[bool]) -> None:
    """Permit downgrade only for explicitly authorized temp-file SQLite tests."""
    if connection.dialect.name != "sqlite" or not authorized:
        raise RuntimeError("Downgrade is permitted only from an explicitly authorized test SQLite run.")
    database = connection.engine.url.database
    if database in (None, "", ":memory:"):
        return
    database_path = os.path.realpath(database)
    temp_root = os.path.realpath(tempfile.gettempdir())
    if os.path.commonpath([database_path, temp_root]) != temp_root:
        raise RuntimeError("Downgrade SQLite file is outside the system temporary directory.")
