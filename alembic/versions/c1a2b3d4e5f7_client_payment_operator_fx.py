"""client_payment_operator_and_fx_diff

还款归属收银员，并记录汇率差（Bs 口径）。

Revision ID: c1a2b3d4e5f7
Revises: f4a5b6c7d8e9
Create Date: 2026-12-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c1a2b3d4e5f7"
down_revision: Union[str, None] = "f4a5b6c7d8e9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "clientpaymentrecord",
        sa.Column("operator", sa.String(length=100), nullable=False, server_default=""),
    )
    op.add_column(
        "clientpaymentrecord",
        sa.Column("fx_diff_bs", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_index(
        "ix_clientpaymentrecord_operator",
        "clientpaymentrecord",
        ["operator"],
        unique=False,
    )

    # 历史无班次的还款：若其时间点只有一个未关闭班次，就补上；多个则不猜。
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, timestamp FROM clientpaymentrecord WHERE shift_id IS NULL"
        )
    ).fetchall()
    for record_id, ts in rows:
        if ts is None:
            continue
        stamp = ts.strftime("%Y-%m-%d %H:%M:%S") if hasattr(ts, "strftime") else str(ts)
        candidates = conn.execute(
            sa.text(
                "SELECT id, operator FROM cashregistersession "
                "WHERE opened_at <= :stamp "
                "AND (closed_at IS NULL OR closed_at >= :stamp)"
            ),
            {"stamp": stamp},
        ).fetchall()
        if len(candidates) == 1:
            shift_id, operator = candidates[0]
            conn.execute(
                sa.text(
                    "UPDATE clientpaymentrecord SET shift_id = :shift_id, operator = :operator "
                    "WHERE id = :record_id"
                ),
                {"shift_id": shift_id, "operator": operator or "", "record_id": record_id},
            )


def downgrade() -> None:
    op.drop_index("ix_clientpaymentrecord_operator", table_name="clientpaymentrecord")
    op.drop_column("clientpaymentrecord", "fx_diff_bs")
    op.drop_column("clientpaymentrecord", "operator")
