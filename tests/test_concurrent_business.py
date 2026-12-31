"""业务并发回归测试：验证 README #3/#10/#11 的原子性修复。

断言哲学：只测「行为契约」——成功数、失败数、最终值。
不绑定内部 SQL 写法，因此未来换 SELECT FOR UPDATE 也不破。
"""

import itertools
import os
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlmodel import Session, select

# 审计批次6：SQLite 下 FOR UPDATE 被 SQLAlchemy 静默丢弃，这些用例的
# 「1 成功 / N 失败」全靠 SQLite 写串行化保绿，本地绿是误导。
# 只在真实 PostgreSQL（TEST_DB_URL）下运行；CI 的 PG 段会继续覆盖。
pytestmark = pytest.mark.skipif(
    os.getenv("TEST_DB_URL") is None,
    reason="FOR UPDATE 语义需真实 PostgreSQL（SQLite 下用例假绿）",
)

from app.models import PaymentMethodConfig, Product, Client
from tests.concurrent_helpers import run_concurrently
from tests.shift_helpers import open_cash_shift


# ────── 测试 1：手工出库并发（README #10）──────
def test_concurrent_stock_out_single_winner(concurrent_engine, concurrent_client):
    """库存 1，5 并发 OUT → 1 成功 4 拒绝，库存落到 0（不为负）。"""
    with Session(concurrent_engine) as s:
        part = Product(code="CONC-OUT", name="测试件", brand="GENERAL",
                        stock=1, price=10.0, tax_rate=0.0)
        s.add(part); s.commit()
        pid = part.id

    payload = {"type": "OUT", "part_code": "CONC-OUT", "part_name": "测试件",
               "quantity": 1, "unit_price": 10.0}

    def call():
        r = concurrent_client.post("/api/transactions", json=payload)
        return ("OK", r.status_code)

    results = run_concurrently(call, n=5)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 1, f"200 数={codes.count(200)} codes={codes}"
    assert codes.count(400) == 4, f"400 数={codes.count(400)} codes={codes}"

    with Session(concurrent_engine) as s:
        assert s.get(Product, pid).stock == 0


# ────── 测试 2：并发还款无丢失更新（README #11）──────
def test_concurrent_repay_no_lost_update(monkeypatch, concurrent_engine, concurrent_client):
    """欠款 100，5×10 并发还款 → 最终 50（不是 90）。"""
    open_cash_shift(concurrent_client)
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100.0")),
    )

    with Session(concurrent_engine) as s:
        c = Client(name="CONC-PAY", debt=100.0, credit_limit=500.0)
        s.add(c); s.commit()
        cid = c.id

    payload = {"client_name": "CONC-PAY", "amount_paid": 10.0, "currency": "USD"}

    def call():
        r = concurrent_client.post("/api/clients/repay", json=payload)
        return ("OK", r.status_code)

    results = run_concurrently(call, n=5)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 5, f"codes={codes}"

    with Session(concurrent_engine) as s:
        debt = s.get(Client, cid).debt
    assert abs(debt - 50.0) < 0.01, f"debt={debt}，期望 50（丢失更新会是 90）"


# ────── 测试 3：并发生成报价不修改客户欠款 ──────
def test_concurrent_quotations_do_not_change_client_debt(monkeypatch, concurrent_engine, concurrent_client):
    """3 张并发挂账报价均可生成，但报价不增加客户欠款。"""
    # 打桩：汇率、编号、PDF（避免外部 API / 文件写入 / 编号撞车）
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100.0")),
    )
    monkeypatch.setattr("app.routers.quotations.build_quotation_pdf",
                        lambda **kw: None, raising=False)
    _counter = itertools.count(1)
    monkeypatch.setattr("app.routers.quotations.make_quotation_no",
                        lambda *args, **kwargs: f"QTEST-{next(_counter):04d}", raising=False)

    with Session(concurrent_engine) as s:
        c = Client(name="CONC-CREDIT", debt=0.0, credit_limit=100.0)
        s.add(c); s.commit()

    payload = {
        "client_name": "CONC-CREDIT",
        "payment_method": "Fiado",
        "lang": "es",
        "items": [{"code": "FAKE-1", "name": "测试件", "brand": "GENERAL",
                   "quantity": 1, "price": 40.0}],
    }

    def call():
        r = concurrent_client.post("/api/quotations/generate", json=payload)
        return ("OK", r.status_code)

    results = run_concurrently(call, n=3)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 3, f"200 数={codes.count(200)} codes={codes}"

    with Session(concurrent_engine) as s:
        debt = s.exec(select(Client).where(Client.name == "CONC-CREDIT")).first().debt
    assert abs(debt) < 0.01, f"报价不应增加欠款，实际 debt={debt}"


# ────── 测试 4：并发退货唯一成功（README #8）──────
def test_concurrent_refund_single_winner(concurrent_engine, concurrent_client):
    """库存 10、订单 1 件，3 并发退货 → 1 成功 2 拒绝，库存只回滚一次到 11。"""
    from app.models import Order, OrderItem

    open_cash_shift(concurrent_client)

    with Session(concurrent_engine) as s:
        part = Product(code="CONC-REFUND", name="退货测试件", brand="GENERAL",
                        stock=10, price=100.0, cost_price=50.0, tax_rate=0.0)
        s.add(part); s.commit(); s.refresh(part)
        pid = part.id

        order = Order(
            order_no="ORD-CONC-REFUND-1",
            client_name="Cliente General",
            operator="test_bot",
            total_usd=100.0,
            total_bs=10000.0,
            bcv_rate=100.0,
            payment_method="Cash_USD",
            status="COMPLETED",
            payment_status="PAID",
            paid_amount_usd=100.0,
        )
        s.add(order); s.commit(); s.refresh(order)
        oid = order.id

        item = OrderItem(
            order_id=oid, part_id=pid, code="CONC-REFUND", name="退货测试件",
            quantity=1, price_usd=100.0, subtotal_usd=100.0,
            base_quantity=1, cost_price_usd=50.0, tax_rate=0.0,
        )
        s.add(item); s.commit()

    def call():
        r = concurrent_client.post(f"/api/pos/orders/{oid}/refund")
        return ("OK", r.status_code)

    results = run_concurrently(call, n=3)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 1, f"200 数={codes.count(200)} codes={codes}"
    assert codes.count(400) == 2, f"400 数={codes.count(400)} codes={codes}"

    with Session(concurrent_engine) as s:
        final_stock = s.get(Product, pid).stock
        final_status = s.get(Order, oid).status
    assert final_stock == 11, f"库存={final_stock}，期望 11（抢占失效会变 13）"
    assert final_status == "REFUNDED", f"status={final_status}"


def test_concurrent_same_request_id_batch_movement_applies_once(
    concurrent_engine, concurrent_client
):
    with Session(concurrent_engine) as s:
        part = Product(
            code="CONC-IDEM",
            name="并发幂等件",
            brand="GENERAL",
            stock=0,
            price=10.0,
            tax_rate=0.0,
        )
        s.add(part)
        s.commit()
        pid = part.id

    body = {
        "direction": "IN",
        "reason": "MANUAL_RECEIPT",
        "request_id": "batch-concurrent-001",
        "items": [{"part_id": pid, "quantity": 3, "unit_price": 10.0}],
    }

    def call():
        r = concurrent_client.post("/api/inventory/batch-movements", json=body)
        return ("OK", r.status_code)

    results = run_concurrently(call, n=5)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 5, f"codes={codes}"

    with Session(concurrent_engine) as s:
        assert s.get(Product, pid).stock == 3


def test_concurrent_batch_out_single_winner(concurrent_engine, concurrent_client):
    """库存 1，5 个并发出库批次只能成功 1 个，库存不得为负。"""
    with Session(concurrent_engine) as s:
        part = Product(
            code="CONC-BATCH-OUT",
            name="并发批次出库件",
            brand="GENERAL",
            stock=1,
            price=10.0,
            tax_rate=0.0,
        )
        s.add(part)
        s.commit()
        pid = part.id

    body = {
        "direction": "OUT",
        "reason": "DAMAGE",
        "items": [{"part_id": pid, "quantity": 1, "unit_price": 1.0}],
    }

    def call():
        r = concurrent_client.post("/api/inventory/batch-movements", json=body)
        return ("OK", r.status_code)

    results = run_concurrently(call, n=5)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 1, f"codes={codes}"
    assert codes.count(400) == 4, f"codes={codes}"

    with Session(concurrent_engine) as s:
        assert s.get(Product, pid).stock == 0


def test_concurrent_audit_single_winner(concurrent_engine, concurrent_client):
    """库存 1，两个盘点同时把实际库存改成 0，只能有一个成功。"""
    with Session(concurrent_engine) as s:
        part = Product(
            code="CONC-AUDIT",
            name="并发盘点件",
            brand="GENERAL",
            stock=1,
            price=10.0,
            cost_price=1.0,
            tax_rate=0.0,
        )
        s.add(part)
        s.commit()
        pid = part.id

    bodies = [
        {
            "items": [{"part_id": pid, "expected_stock": 1, "actual_stock": 0}],
            "reason": "Conteo concurrente",
            "request_id": f"audit-concurrent-{i}",
        }
        for i in range(2)
    ]

    def call():
        r = concurrent_client.post("/api/inventory/audit", json=bodies.pop())
        return ("OK", r.status_code)

    results = run_concurrently(call, n=2)
    codes = [r[1] for r in results if r]
    assert codes.count(200) == 1, f"codes={codes}"
    assert codes.count(409) == 1, f"codes={codes}"

    with Session(concurrent_engine) as s:
        assert s.get(Product, pid).stock == 0

# ────── 测试：冷库并发首次初始化支付方式不冲突、不提前提交 ──────
def test_concurrent_payment_method_defaults_seed_once(concurrent_engine):
    from app.services import payment_methods

    def call():
        with Session(concurrent_engine) as s:
            payment_methods.ensure_defaults(s)
            rows = payment_methods.list_methods(s)
            s.commit()
            return ("OK", len(rows))

    results = run_concurrently(call, n=4)
    assert all(
        r and r[0] == "OK" and r[1] == len(payment_methods.DEFAULT_METHODS)
        for r in results
    ), results

    with Session(concurrent_engine) as s:
        rows = s.exec(select(PaymentMethodConfig)).all()
        assert len(rows) == len(payment_methods.DEFAULT_METHODS)
        assert len({row.code for row in rows}) == len(rows)


# ────── 测试：冷库并发首次初始化内置 Cashea 渠道只保留一条 ──────
def test_concurrent_builtin_cashea_channel_seed_once(concurrent_engine):
    from sqlalchemy import func

    from app.models import PaymentChannel
    from app.services.payment_channels import ensure_builtin_cashea_channel

    def call():
        with Session(concurrent_engine) as s:
            row = ensure_builtin_cashea_channel(s, commit=True)
            return ("OK", row.id)

    results = run_concurrently(call, n=4)
    assert all(r and r[0] == "OK" for r in results), results
    ids = {r[1] for r in results}
    assert len(ids) == 1, results

    with Session(concurrent_engine) as s:
        rows = s.exec(
            select(PaymentChannel).where(
                func.lower(PaymentChannel.name) == "cashea"
            )
        ).all()
        assert len(rows) == 1
        assert rows[0].id in ids
        assert rows[0].requires_reference is True
        assert rows[0].is_active is True
