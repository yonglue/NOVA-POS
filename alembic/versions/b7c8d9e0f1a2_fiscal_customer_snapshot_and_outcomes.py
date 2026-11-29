"""fiscal customer snapshot and mock outcomes

Revision ID: b7c8d9e0f1a2
Revises: 7ebd868776bc
Create Date: 2026-11-28
"""

from alembic import op
import sqlalchemy as sa
import sqlmodel


revision = "b7c8d9e0f1a2"
down_revision = "7ebd868776bc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("client_rif", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=True),
    )
    op.add_column(
        "fiscal_document",
        sa.Column("client_name", sqlmodel.sql.sqltypes.AutoString(length=150), nullable=True),
    )
    op.add_column(
        "fiscal_document",
        sa.Column("client_rif", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("fiscal_document", "client_rif")
    op.drop_column("fiscal_document", "client_name")
    op.drop_column("orders", "client_rif")
