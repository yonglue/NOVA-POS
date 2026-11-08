"""SQLite 外键强制开关的行为测试。

TK_SQLITE_FK=1 时，PRAGMA foreign_keys=ON，被引用的行删除会失败。
默认关闭（保护本地开发），CI 里有一个 job 显式开启验证。
"""
import os

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel

from app.models import AutoPart, Order, OrderItem


def _make_engine_with_fk(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path}/fk_test.db",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    return engine


def test_fk_blocks_delete_of_referenced_part(tmp_path):
    """订单明细引用了商品时，删除该商品应失败（外键约束生效）。"""
    engine = _make_engine_with_fk(tmp_path)
    with Session(engine) as s:
        p = AutoPart(oem="FK-1", name="P", stock=1, price=10.0, cost_price=5.0)
        s.add(p); s.commit(); s.refresh(p)
        pid = p.id

        o = Order(
            order_no="FK-O1", client_name="C", operator="U",
            payment_method="Cash_USD", total_usd=10.0, total_bs=365.0,
            bcv_rate=36.5, status="COMPLETED", payment_status="PAID",
        )
        s.add(o); s.commit(); s.refresh(o)

        s.add(OrderItem(
            order_id=o.id, part_id=pid, oem="FK-1", name="P",
            quantity=1, price_usd=10.0, subtotal_usd=10.0,
        ))
        s.commit()

    # 删除被引用的商品：外键开启时抛 IntegrityError。
    # 注意：SQLite 在 execute() 阶段就检查 FK，不是 commit() 阶段。
    with Session(engine) as s, pytest.raises(IntegrityError):
        s.execute(text(f"DELETE FROM autopart WHERE id = {pid}"))
        s.commit()


def test_fk_allows_delete_of_unreferenced_part(tmp_path):
    """没有被引用的商品，删除正常。"""
    engine = _make_engine_with_fk(tmp_path)
    with Session(engine) as s:
        p = AutoPart(oem="FK-2", name="P2", stock=1, price=10.0, cost_price=5.0)
        s.add(p); s.commit(); s.refresh(p)
        pid = p.id

    with Session(engine) as s:
        s.execute(text(f"DELETE FROM autopart WHERE id = {pid}"))
        s.commit()  # 不应抛
