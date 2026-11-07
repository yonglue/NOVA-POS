"""backfill inventorytransaction.balance_after

Revision ID: b5d9e3f7a1c8
Revises: e2b8f1c3a9d7
Create Date: 2026-11-07

balance_after 是后加列，历史行全是 NULL，台账无法逐行核对。
回填方式：从当前库存倒推 —— 最新一条流水等于当前库存，往前依次减去本条变动量。
这样回填后台账末端必然与 autopart.stock 对齐，不会凭空造出差异。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b5d9e3f7a1c8"
down_revision: Union[str, Sequence[str], None] = "e2b8f1c3a9d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

POSITIVE_TYPES = {"IN", "REFUND", "PURCHASE_RECEIVE", "RETURN", "ADJUST_IN"}
NEGATIVE_TYPES = {"OUT", "SALE", "ISSUE", "ADJUST_OUT"}


def _signed_quantity(tx_type, quantity):
    kind = (tx_type or "").upper()
    qty = int(quantity or 0)
    if kind in POSITIVE_TYPES:
        return qty
    if kind in NEGATIVE_TYPES:
        return -qty
    return None


def upgrade() -> None:
    conn = op.get_bind()

    stock = {
        row[0]: int(row[1] or 0)
        for row in conn.exec_driver_sql("SELECT id, stock FROM autopart").fetchall()
    }
    oem_to_ids = {}
    for pid, oem in conn.exec_driver_sql("SELECT id, oem FROM autopart").fetchall():
        oem_to_ids.setdefault(oem, []).append(pid)

    rows = conn.exec_driver_sql(
        "SELECT id, part_id, part_oem, type, quantity, balance_after "
        "FROM inventorytransaction ORDER BY id DESC"
    ).fetchall()

    running = {}
    pending = []
    updated = skipped = unknown = 0

    for row_id, part_id, part_oem, tx_type, quantity, balance_after in rows:
        if part_id is None:
            candidates = oem_to_ids.get(part_oem, [])
            if len(candidates) == 1:
                part_id = candidates[0]
        if part_id is None or part_id not in stock:
            skipped += 1
            continue

        if balance_after is not None:
            running[part_id] = int(balance_after)
            continue

        delta = _signed_quantity(tx_type, quantity)
        if delta is None:
            unknown += 1
            continue

        current = running.get(part_id, stock[part_id])
        pending.append({"id": row_id, "bal": current})
        running[part_id] = current - delta
        updated += 1

        if len(pending) >= 500:
            conn.execute(
                sa.text("UPDATE inventorytransaction SET balance_after=:bal WHERE id=:id"),
                pending,
            )
            pending = []

    if pending:
        conn.execute(
            sa.text("UPDATE inventorytransaction SET balance_after=:bal WHERE id=:id"),
            pending,
        )

    print(
        "✅ balance_after 回填完成: %d 行；跳过 %d 行（商品已删除/无法唯一匹配）；未知类型 %d 行"
        % (updated, skipped, unknown)
    )


def downgrade() -> None:
    # 回填是修正历史数据，回退时不应把正确的结余清空
    pass
