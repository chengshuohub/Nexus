"""Add an explicit stable server-list order.

Revision ID: 0002_server_sort_order
Revises: 0001_initial
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import context, op

from migrations.safety import assert_test_sqlite_downgrade

revision: str = "0002_server_sort_order"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "servers",
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    connection = op.get_bind()
    server_ids = connection.execute(
        sa.text("SELECT id FROM servers ORDER BY created_at, id")
    ).scalars().all()
    for order, server_id in enumerate(server_ids):
        connection.execute(
            sa.text("UPDATE servers SET sort_order = :order WHERE id = :server_id"),
            {"order": order, "server_id": server_id},
        )


def downgrade() -> None:
    assert_test_sqlite_downgrade(
        op.get_bind(),
        context.config.attributes.get("allow_test_downgrade"),
    )
    with op.batch_alter_table("servers") as batch_op:
        batch_op.drop_column("sort_order")
