"""重置税控边界收紧前遗留的孤儿挂账单（#10 用户拍板：重置为 NOT_REQUIRED）

Revision ID: ab12cd34ef56
Revises: d9e0f1a2b3c4
Create Date: 2026-12-07
"""
from alembic import op

revision = "ab12cd34ef56"
down_revision = "d9e0f1a2b3c4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 4.12 税控边界收紧后，document_kind=INTERNAL_SALE 的内部单不再允许进入
    # 待开票队列；升级前打标的 PENDING 内部单成为永远补不了票的孤儿。
    # 按审计结论 #10 重置为 NOT_REQUIRED（内部销售本就不出税控票）。
    op.execute(
        "UPDATE orders SET billing_status = 'NOT_REQUIRED' "
        "WHERE billing_status = 'PENDING' AND document_kind = 'INTERNAL_SALE'"
    )
    # FISCAL_INVOICE 的 PENDING 是真实待开票队列，保持不动。


def downgrade() -> None:
    # 语义不可逆：升级后无法区分「曾经是孤儿」与本来就 NOT_REQUIRED 的单，
    # 因此不做回写。
    pass
