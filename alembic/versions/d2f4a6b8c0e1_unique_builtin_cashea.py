"""dedupe built-in Cashea channel and enforce one built-in row.

Revision ID: d2f4a6b8c0e1
Revises: f7e6d5c4b3a2
Create Date: 2026-12-31
"""

from datetime import datetime

from alembic import op
import sqlalchemy as sa


revision = "d2f4a6b8c0e1"
down_revision = "f7e6d5c4b3a2"
branch_labels = None
depends_on = None


INDEX_NAME = "uq_payment_channels_builtin_key"


def _table():
    return sa.table(
        "payment_channels",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("builtin_key", sa.String),
        sa.column("currency", sa.String),
        sa.column("requires_reference", sa.Boolean),
        sa.column("is_active", sa.Boolean),
        sa.column("sort_order", sa.Integer),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )


def upgrade():
    op.add_column(
        "payment_channels",
        sa.Column("builtin_key", sa.String(length=20), nullable=True),
    )

    bind = op.get_bind()
    table = _table()
    rows = bind.execute(
        sa.select(table.c.id)
        .where(sa.func.lower(table.c.name) == "cashea")
        .order_by(table.c.id.asc())
    ).all()
    now = datetime.utcnow()
    values = {
        "name": "Cashea",
        "builtin_key": "cashea",
        "currency": "Bs",
        "requires_reference": True,
        "is_active": True,
        "sort_order": 0,
        "updated_at": now,
    }
    if not rows:
        bind.execute(table.insert().values(**values, created_at=now))
    else:
        keep_id = rows[0][0]
        duplicate_ids = [row[0] for row in rows[1:]]
        if duplicate_ids:
            bind.execute(
                table.delete().where(
                    sa.and_(
                        table.c.id.in_(duplicate_ids),
                        table.c.builtin_key.is_(None),
                    )
                )
            )
        bind.execute(table.update().where(table.c.id == keep_id).values(**values))

    op.create_index(
        INDEX_NAME,
        "payment_channels",
        ["builtin_key"],
        unique=True,
    )


def downgrade():
    op.drop_index(INDEX_NAME, table_name="payment_channels")
    with op.batch_alter_table("payment_channels") as batch:
        batch.drop_column("builtin_key")
