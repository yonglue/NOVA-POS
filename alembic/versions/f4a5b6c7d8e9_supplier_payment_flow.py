"""supplier payment attachment and manual allocation

Revision ID: f4a5b6c7d8e9
Revises: e3f4a5b6c7d8
Create Date: 2026-12-02
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f4a5b6c7d8e9"
down_revision: Union[str, Sequence[str], None] = "e3f4a5b6c7d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {c["name"] for c in sa.inspect(bind).get_columns("supplierpaymentrecord")}
    if "attachment_url" not in columns:
        op.add_column(
            "supplierpaymentrecord",
            sa.Column("attachment_url", sa.String(length=500), nullable=True),
        )
        op.add_column(
            "supplierpaymentrecord",
            sa.Column("attachment_name", sa.String(length=255), nullable=True),
        )
        op.add_column(
            "supplierpaymentrecord",
            sa.Column(
                "allocation_mode",
                sa.String(length=10),
                nullable=False,
                server_default="AUTO",
            ),
        )
        op.add_column(
            "supplierpaymentrecord",
            sa.Column("exchange_rate_note", sa.String(length=255), nullable=True),
        )
        op.add_column(
            "supplierpaymentrecord",
            sa.Column("request_id", sa.String(length=64), nullable=True),
        )
    indexes = {i["name"] for i in sa.inspect(bind).get_indexes("supplierpaymentrecord")}
    if "ix_supplierpaymentrecord_request_id" not in indexes:
        op.create_index(
            "ix_supplierpaymentrecord_request_id",
            "supplierpaymentrecord",
            ["request_id"],
            unique=True,
        )


def downgrade() -> None:
    indexes = {i["name"] for i in sa.inspect(op.get_bind()).get_indexes("supplierpaymentrecord")}
    if "ix_supplierpaymentrecord_request_id" in indexes:
        op.drop_index(
            "ix_supplierpaymentrecord_request_id",
            table_name="supplierpaymentrecord",
        )
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("supplierpaymentrecord")}
    for name in (
        "request_id",
        "exchange_rate_note",
        "allocation_mode",
        "attachment_name",
        "attachment_url",
    ):
        if name in columns:
            op.drop_column("supplierpaymentrecord", name)
