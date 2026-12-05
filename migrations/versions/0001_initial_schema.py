"""Initial VPS panel schema.

Revision ID: 0001_initial
Revises:
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects import mysql
from migrations.safety import assert_test_sqlite_downgrade, preflight_empty_target

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_timestamp_type = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql")
_MYSQL_TABLE_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def _assert_empty_initial_target() -> None:
    if context.is_offline_mode():
        raise RuntimeError("Initial migration requires online empty-target verification.")
    connection = op.get_bind()
    preflight_empty_target(connection)


def _assert_test_sqlite_downgrade() -> None:
    connection = op.get_bind()
    assert_test_sqlite_downgrade(
        connection,
        context.config.attributes.get("allow_test_downgrade"),
    )


def upgrade() -> None:
    _assert_empty_initial_target()
    if op.get_bind().dialect.name == "mysql":
        # Alembic creates its version table before invoking this revision.
        op.execute(
            "ALTER TABLE alembic_version ENGINE=InnoDB, "
            "CONVERT TO CHARACTER SET utf8mb4"
        )
    op.create_table(
        "servers",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("host", sa.String(length=45), nullable=False),
        sa.Column("region", sa.String(length=100), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("operating_system", sa.String(length=160), nullable=False),
        sa.Column("cpu_model", sa.String(length=160), nullable=False),
        sa.Column("cpu_cores", sa.Integer(), nullable=False),
        sa.Column("created_at", _timestamp_type, nullable=False),
        sa.Column("updated_at", _timestamp_type, nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("uptime", sa.String(length=64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("cpu_percent", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("memory_used_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("memory_total_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("disk_used_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("disk_total_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("network_upload_mb_s", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("network_download_mb_s", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("metrics_collected_at", _timestamp_type, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("host"),
        **_MYSQL_TABLE_OPTIONS
    )
    op.create_table(
        "app_metadata",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        **_MYSQL_TABLE_OPTIONS
    )
    op.create_table(
        "monitoring_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("server_id", sa.String(length=64), nullable=False),
        sa.Column("sampled_at", _timestamp_type, nullable=False),
        sa.Column("cpu_percent", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("memory_used_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("memory_total_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("disk_used_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("disk_total_gb", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("network_upload_mb_s", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("network_download_mb_s", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["server_id"], ["servers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **_MYSQL_TABLE_OPTIONS
    )
    op.create_index(
        "ix_monitoring_history_server_sampled",
        "monitoring_history",
        ["server_id", "sampled_at"],
        unique=False,
    )


def downgrade() -> None:
    _assert_test_sqlite_downgrade()
    op.drop_index("ix_monitoring_history_server_sampled", table_name="monitoring_history")
    op.drop_table("monitoring_history")
    op.drop_table("app_metadata")
    op.drop_table("servers")
