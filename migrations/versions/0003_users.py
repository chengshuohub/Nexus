"""Add users table for OAuth2 login and role-based permissions.

Revision ID: 0003_users
Revises: 0002_server_sort_order
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects import mysql

from migrations.safety import assert_test_sqlite_downgrade

revision: str = "0003_users"
down_revision: Union[str, None] = "0002_server_sort_order"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False, server_default="viewer"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql"),
            nullable=False,
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
    )


def downgrade() -> None:
    assert_test_sqlite_downgrade(
        op.get_bind(),
        context.config.attributes.get("allow_test_downgrade"),
    )
    op.drop_table("users")
