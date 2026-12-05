"""Alembic environment with explicit target configuration and empty-DB guard."""

import logging.config
import os
from typing import Optional

from alembic import context
from sqlalchemy import Connection, Engine, create_engine
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

from backend.app.models import Base
from migrations.safety import preflight_empty_target, validate_database_url

config = context.config
if config.config_file_name is not None:
    logging.config.fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _url_from_environment() -> URL:
    return validate_database_url(os.environ.get("VPS_PANEL_MIGRATION_DATABASE_URL", ""))


def include_object(object_, name, type_, reflected, compare_to):
    """Keep Alembic's own bookkeeping table out of model autogeneration diffs."""
    return not (type_ == "table" and name == "alembic_version")


def run_migrations_offline() -> None:
    url = _url_from_environment()
    context.configure(
        url=url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    supplied_connection: Optional[Connection] = config.attributes.get("connection")
    if supplied_connection is not None:
        preflight_empty_target(supplied_connection)
        context.configure(
            connection=supplied_connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    url = _url_from_environment()
    connectable: Engine = create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
    )
    try:
        with connectable.connect() as connection:
            preflight_empty_target(connection)
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                include_object=include_object,
            )
            with context.begin_transaction():
                context.run_migrations()
            # MySQL DDL implicitly commits, while Alembic's version-table DML
            # may leave a SQLAlchemy transaction open when transactional_ddl
            # is disabled. Persist the revision record before closing the
            # connection so the next upgrade can distinguish a completed
            # schema from unversioned objects.
            connection.commit()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
