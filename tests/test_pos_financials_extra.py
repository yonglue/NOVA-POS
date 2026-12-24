"""POS 资金路径的补充测试。

覆盖 `pos.py` 里此前没有自动化保护的 3 段分支：
1. 挂账结账：写 `Client.debt`（核心资金路径，写错就是客户欠款数据错）
2. 挂账客户不存在：应 400，不能静默创建无主欠款
3. 同一 编码 多品牌歧义：应 400，不能随便扣一个品牌的库存
"""
import pytest
from sqlmodel import Session
from app.models import Product, Client, Order


def _create_part(engine, code="POS-FIN", brand="GENERAL", stock=10, price=100.0):
    with Session(engine) as s:
        p = Product(code=code, name="资金测试件", brand=brand,
                     stock=stock, price=price, cost_price=50.0, tax_rate=0.16)
        s.add(p)
        s.commit()
        s.refresh(p)
        return p.id


def _create_client(engine, name="Cliente Fiado", credit_limit=1000.0, debt=0.0):
    with Session(engine) as s:
        c = Client(name=name, credit_limit=credit_limit, debt=debt)
        s.add(c)
        s.commit()
        s.refresh(c)
        return c.id


def _payload(code="POS-FIN", brand="GENERAL", qty=1, price=100.0,
             payment_method="Cash_USD", client_name="Cliente General",
             sale_mode="mayor"):
    return {
        "client_name": client_name,
        "items": [{"code": code, "name": "资金测试件", "brand": brand,
                   "quantity": qty, "price": price}],
        "payment_method": payment_method,
        "sale_mode": sale_mode,
        "bcv_rate": 100.0,
        "igtf_amount": 0.0,
        "payment_splits": None,
    }


def test_debt_payment_updates_client_debt(concurrent_client, concurrent_engine):
    """挂账结账：Client.debt 必须增加，订单状态 UNPAID、paid_amount=0。"""
    _create_part(concurrent_engine, code="POS-DEBT")
    cid = _create_client(concurrent_engine, name="Cliente Fiado Test", credit_limit=1000.0)

    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(code="POS-DEBT", payment_method="Fiado",
                                               client_name="Cliente Fiado Test"))
    assert res.status_code == 200, res.text
    order_id = res.json()["order_id"]

    with Session(concurrent_engine) as s:
        client = s.get(Client, cid)
        order = s.get(Order, order_id)
        assert abs(client.debt - 100.0) < 0.01, f"挂账后欠款应为 100，实际 {client.debt}"
        assert order.payment_status == "UNPAID"
        assert abs(order.paid_amount_usd) < 0.01


def test_debt_payment_without_client_rejected(concurrent_client, concurrent_engine):
    """挂账但客户不存在 → 400，不能创建无主欠款订单。"""
    _create_part(concurrent_engine, code="POS-DEBT-NOCLIENT")
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(code="POS-DEBT-NOCLIENT",
                                               payment_method="Fiado",
                                               client_name="Cliente No Existe"))
    assert res.status_code == 400, res.text
    # 订单不应被创建
    with Session(concurrent_engine) as s:
        orders = s.exec(
            __import__("sqlmodel").select(Order).where(Order.client_name == "Cliente No Existe")
        ).all()
        assert len(orders) == 0


def test_ambiguous_code_without_brand_rejected(concurrent_client, concurrent_engine):
    """同一 编码 有多个品牌，且未指定 brand → 400（不能随便扣一个）。"""
    _create_part(concurrent_engine, code="POS-AMBIG", brand="BRAND-A")
    _create_part(concurrent_engine, code="POS-AMBIG", brand="BRAND-B")

    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(code="POS-AMBIG", brand=""))
    assert res.status_code == 400, res.text


def test_debt_order_refund_reverses_client_debt(concurrent_client, concurrent_engine):
    """挂账订单退款：Client.debt 必须冲减，库存回滚，台账记 REFUND。

    现有测试只覆盖了现金订单的并发退款（只验状态抢占），
    挂账分支 `process_refund_transactions` 的欠款冲减此前无测试。
    """
    from app.models import InventoryTransaction, OrderItem
    from sqlmodel import select

    # 1) 造商品（库存 5）和客户（欠款 100）
    with Session(concurrent_engine) as s:
        part = Product(code="POS-REFUND-DEBT", name="挂账退款测试",
                        brand="GENERAL", stock=5, price=100.0,
                        cost_price=50.0, tax_rate=0.0)
        s.add(part); s.commit(); s.refresh(part)
        pid = part.id

        client = Client(name="Cliente Refund Debt", credit_limit=1000.0, debt=100.0)
        s.add(client); s.commit(); s.refresh(client)
        cid = client.id

        # 2) 造一张挂账订单：total=100, paid=0, UNPAID
        order = Order(
            order_no="ORD-REFUND-DEBT-1",
            client_name="Cliente Refund Debt",
            client_id=cid,
            operator="test_bot",
            base_amount_usd=100.0,
            tax_amount_usd=0.0,
            total_usd=100.0,
            total_bs=10000.0,
            bcv_rate=100.0,
            payment_method="Fiado",
            status="COMPLETED",
            payment_status="UNPAID",
            paid_amount_usd=0.0,
        )
        s.add(order); s.commit(); s.refresh(order)
        oid = order.id

        s.add(OrderItem(
            order_id=oid, part_id=pid, code="POS-REFUND-DEBT", name="挂账退款测试",
            quantity=1, price_usd=100.0, subtotal_usd=100.0,
            base_quantity=1, cost_price_usd=50.0, tax_rate=0.0,
        ))
        s.commit()

    # 3) 退款：明确实际出款渠道
    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={"refund_method": "Pago_Movil", "refund_reference": "PM-REF-1"},
    )
    assert res.status_code == 200, res.text

    # 4) 校验：库存回滚 5→6、客户欠款 100→0、台账新增 REFUND 记录
    with Session(concurrent_engine) as s:
        part = s.get(Product, pid)
        assert part.stock == 6, f"库存应回滚到 6，实际 {part.stock}"

        client = s.get(Client, cid)
        assert abs(client.debt) < 0.01, f"欠款应冲减到 0，实际 {client.debt}"

        refunds = s.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.part_id == pid,
                InventoryTransaction.type == "REFUND",
            )
        ).all()
        assert len(refunds) == 1
        assert refunds[0].balance_after == 6
        assert refunds[0].operator == "test_bot"

        from app.models import OrderRefundRecord
        refund_record = s.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)
        ).one()
        assert refund_record.refund_method == "Pago_Movil"
        assert refund_record.refund_reference == "PM-REF-1"
        # 必须使用原订单汇率快照，而不是退款时重新取汇率。
        assert refund_record.refund_bcv_rate == 100.0


def test_supplier_payment_reduces_debt_and_allocates(client, session):
    """供应商付款：扣 debt_usd、写付款记录、FIFO 核销未付采购单。

    此端点此前零测试——扣错 debt_usd 就是应付账款数据永久错。
    """
    from decimal import Decimal
    from sqlmodel import select
    from app.models import PurchaseOrder, Supplier, SupplierPaymentRecord

    # 造供应商：应付 500
    sup = Supplier(name="Proveedor Test Pay", debt_usd=500.0, payment_terms=30)
    session.add(sup)
    session.commit()
    session.refresh(sup)
    sid = sup.id

    # 造一张已收货、未付的采购单：总额 300
    po = PurchaseOrder(
        po_no="PO-PAY-TEST-1",
        supplier_id=sid,
        supplier_name=sup.name,
        status="RECEIVED",
        payment_status="UNPAID",
        total_amount_usd=300.0,
        paid_amount_usd=0.0,
        items_json="[]",
    )
    session.add(po)
    session.commit()
    session.refresh(po)
    po_id = po.id

    # 付 200 USD
    res = client.post(f"/api/suppliers/{sid}/pay", json={
        "amount_paid": 200.0,
        "currency": "USD",
        "payment_method": "Cash_USD",
        "attachment_url": "/uploads/test.pdf",
    })
    assert res.status_code == 200, res.text

    session.expire_all()
    # 1) 应付减少 500 -> 300
    assert abs(session.get(Supplier, sid).debt_usd - 300.0) < 0.01

    # 2) 采购单被 FIFO 核销：paid 200，状态 PARTIAL
    po = session.get(PurchaseOrder, po_id)
    assert abs(po.paid_amount_usd - 200.0) < 0.01
    assert po.payment_status == "PARTIAL"

    # 3) 付款记录落库
    records = session.exec(
        select(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == sid)
    ).all()
    assert len(records) == 1
    assert abs(records[0].amount_usd - 200.0) < 0.01


def test_supplier_payment_exceeding_debt_rejected(client, session):
    """付款金额超过应付 → 400，不能把 debt_usd 扣成负数。"""
    from app.models import Supplier

    sup = Supplier(name="Proveedor Test Overpay", debt_usd=50.0)
    session.add(sup)
    session.commit()
    session.refresh(sup)
    sid = sup.id

    res = client.post(f"/api/suppliers/{sid}/pay", json={
        "amount_paid": 100.0,
        "currency": "USD",
        "attachment_url": "/uploads/test.pdf",
    })
    assert res.status_code == 400, res.text

    session.expire_all()
    assert abs(session.get(Supplier, sid).debt_usd - 50.0) < 0.01


def test_detal_rejects_credit_sale(concurrent_client, concurrent_engine):
    """Detal 是零售现结：直接调 API 造挂账单也必须被拒绝，且不扣库存/不增欠款。"""
    _create_part(concurrent_engine, code="POS-DETAL-GUARD", stock=5)
    cid = _create_client(concurrent_engine, name="Cliente Detal Guard", credit_limit=1000.0)

    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(
            code="POS-DETAL-GUARD",
            payment_method="Fiado",
            client_name="Cliente Detal Guard",
            sale_mode="detal",
        ),
    )
    assert res.status_code == 400, res.text
    assert "Detal" in res.json().get("detail", ""), res.json()

    with Session(concurrent_engine) as s:
        client = s.get(Client, cid)
        part = s.exec(
            __import__("sqlmodel").select(Product).where(Product.code == "POS-DETAL-GUARD")
        ).one()
        assert abs(client.debt) < 0.01, f"Detal 不应增加欠款，实际 {client.debt}"
        assert part.stock == 5, f"Detal 拒单后库存应回滚，实际 {part.stock}"
        orders = s.exec(
            __import__("sqlmodel").select(Order).where(Order.client_id == cid)
        ).all()
        assert not orders, f"Detal 拒单不应落任何订单，实际 {len(orders)} 张"


def _seed_two_line_order(engine, *, paid=100.0, total=100.0, paid_at_sale=None, status="COMPLETED"):
    """两行订单：A 3×20=60，B 2×20=40，便于验证按数量部分退。"""
    from app.models import OrderItem

    with Session(engine) as s:
        a = Product(code="POS-PART-A", name="部分退款A", brand="GENERAL",
                    stock=10, price=20.0, cost_price=10.0, tax_rate=0.0)
        b = Product(code="POS-PART-B", name="部分退款B", brand="GENERAL",
                    stock=10, price=20.0, cost_price=10.0, tax_rate=0.0)
        s.add(a); s.add(b); s.commit(); s.refresh(a); s.refresh(b)

        order = Order(
            order_no="ORD-PARTIAL-1",
            client_name="Cliente Parcial",
            operator="test_bot",
            base_amount_usd=total,
            tax_amount_usd=0.0,
            igtf_amount_usd=0.0,
            total_usd=total,
            total_bs=total * 100.0,
            bcv_rate=100.0,
            payment_method="Cash_USD",
            status=status,
            payment_status="PAID" if paid >= total else "PARTIAL",
            paid_at_sale_usd=paid if paid_at_sale is None else paid_at_sale,
            paid_amount_usd=paid,
        )
        s.add(order); s.commit(); s.refresh(order)
        oid = order.id
        s.add(OrderItem(
            order_id=oid, part_id=a.id, code=a.code, name=a.name,
            quantity=3, price_usd=20.0, subtotal_usd=60.0,
            base_subtotal_usd=60.0, tax_subtotal_usd=0.0,
            base_quantity=3, cost_price_usd=10.0, tax_rate=0.0,
        ))
        s.add(OrderItem(
            order_id=oid, part_id=b.id, code=b.code, name=b.name,
            quantity=2, price_usd=20.0, subtotal_usd=40.0,
            base_subtotal_usd=40.0, tax_subtotal_usd=0.0,
            base_quantity=2, cost_price_usd=10.0, tax_rate=0.0,
        ))
        s.commit()
        item_a = s.exec(
            __import__("sqlmodel").select(OrderItem).where(OrderItem.order_id == oid, OrderItem.code == "POS-PART-A")
        ).one()
        return oid, a.id, b.id, item_a.id


def test_partial_refund_by_quantity_then_rest(concurrent_client, concurrent_engine):
    """按行数量部分退：第一次只退 A 的 1 件，第二次退剩余，金额/库存/状态都准确。"""
    from sqlmodel import select
    from app.models import OrderItem, OrderRefundRecord, OrderRefundLine

    oid, a_id, b_id, item_a_id = _seed_two_line_order(concurrent_engine)

    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={"refund_method": "Cash_USD", "items": [{"order_item_id": item_a_id, "quantity": 1}]},
    )
    assert res.status_code == 200, res.text
    assert abs(res.json()["refund_amount_usd"] - 20.0) < 0.01
    assert res.json()["order_status"] == "COMPLETED"
    assert res.json()["refund_status"] == "PARTIAL"

    with Session(concurrent_engine) as s:
        assert s.get(Product, a_id).stock == 11
        assert s.get(Product, b_id).stock == 10
        order = s.get(Order, oid)
        assert order.status == "COMPLETED"
        item = s.exec(select(OrderItem).where(OrderItem.id == item_a_id)).one()
        assert item.refunded_quantity == 1
        assert item.refunded_base_quantity == 1
        assert abs(item.refunded_amount_usd - 20.0) < 0.01
        lines = s.exec(select(OrderRefundLine).where(OrderRefundLine.order_item_id == item_a_id)).all()
        assert len(lines) == 1 and lines[0].quantity == 1

    # 超出剩余数量必须拒绝
    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={"refund_method": "Cash_USD", "items": [{"order_item_id": item_a_id, "quantity": 3}]},
    )
    assert res.status_code == 409, res.text

    # 第二次退剩余全部
    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={"refund_method": "Pago_Movil", "refund_reference": "PM-PART-2"},
    )
    assert res.status_code == 200, res.text
    assert abs(res.json()["refund_amount_usd"] - 80.0) < 0.01
    assert res.json()["order_status"] == "REFUNDED"

    with Session(concurrent_engine) as s:
        assert s.get(Product, a_id).stock == 13
        assert s.get(Product, b_id).stock == 12
        order = s.get(Order, oid)
        assert order.status == "REFUNDED"
        records = s.exec(select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)).all()
        assert len(records) == 2
        assert abs(sum(r.refund_amount_usd for r in records) - 100.0) < 0.01
        assert records[1].refund_method == "Pago_Movil"
        all_items = s.exec(select(OrderItem).where(OrderItem.order_id == oid)).all()
        assert all(i.refunded_quantity == i.quantity for i in all_items)


def test_partial_refund_credit_reverses_debt_before_cash(concurrent_client, concurrent_engine):
    """赊账部分退：先冲欠款，欠款冲完才退现金，避免 Cierre 多扣钱箱。"""
    from sqlmodel import select
    from app.models import Client, OrderRefundRecord

    oid, a_id, b_id, item_a_id = _seed_two_line_order(
        concurrent_engine, paid=40.0, total=100.0, paid_at_sale=40.0
    )
    with Session(concurrent_engine) as s:
        c = Client(name="Cliente Parcial", credit_limit=1000.0, debt=60.0)
        s.add(c); s.commit(); s.refresh(c)
        order = s.get(Order, oid)
        order.client_id = c.id
        order.due_date = __import__("datetime").datetime(2026, 11, 1)
        s.add(order)
        cid = c.id
        s.commit()

    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={"refund_method": "Cash_USD", "items": [{"order_item_id": item_a_id, "quantity": 1}]},
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        assert abs(s.get(Client, cid).debt - 40.0) < 0.01
        record = s.exec(select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)).one()
        assert abs(record.refund_amount_usd - 20.0) < 0.01
        assert abs(record.reversed_debt_usd - 20.0) < 0.01
        assert abs(record.returned_paid_usd) < 0.01

    from datetime import date
    from app.services.receivables import overdue_summary
    with Session(concurrent_engine) as s:
        summary = overdue_summary(s, as_of=date(2026, 12, 31))
        assert abs(summary["total_overdue_usd"] - 40.0) < 0.01, summary


def test_refund_request_id_replays_and_rejects_changed_selection(
    concurrent_client, concurrent_engine
):
    from app.models import OrderRefundRecord
    from sqlmodel import select

    oid, a_id, _b_id, item_a_id = _seed_two_line_order(concurrent_engine)
    payload = {
        "request_id": "refund-idem-001",
        "refund_method": "Cash_USD",
        "items": [{"order_item_id": item_a_id, "quantity": 1}],
    }
    first = concurrent_client.post(f"/api/pos/orders/{oid}/refund", json=payload)
    retry = concurrent_client.post(f"/api/pos/orders/{oid}/refund", json=payload)
    changed = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={**payload, "items": [{"order_item_id": item_a_id, "quantity": 2}]},
    )

    assert first.status_code == 200, first.text
    assert retry.status_code == 200, retry.text
    assert retry.json()["idempotent"] is True
    assert changed.status_code == 409, changed.text
    assert changed.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"

    with Session(concurrent_engine) as s:
        assert s.get(Product, a_id).stock == 11
        records = s.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)
        ).all()
        assert len(records) == 1


def test_cash_refund_binds_current_shift(concurrent_client, concurrent_engine):
    """现金退款必须绑定到已开启的钱箱，不另开新班次。"""
    from sqlmodel import select
    from app.models import CashRegisterSession, OrderRefundRecord

    oid, _a_id, _b_id, item_a_id = _seed_two_line_order(concurrent_engine)
    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={
            "refund_method": "Cash_USD",
            "items": [{"order_item_id": item_a_id, "quantity": 1}],
        },
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        open_shifts = s.exec(
            select(CashRegisterSession).where(
                CashRegisterSession.operator == "test_bot",
                CashRegisterSession.status == "OPEN",
            )
        ).all()
        record = s.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)
        ).one()
        # 只应有夹具开的那一个钱箱，退款不能又开出一个
        assert len(open_shifts) == 1
        assert record.shift_id == open_shifts[0].id
        assert record.returned_paid_usd == 20.0


@pytest.mark.no_drawer
def test_cash_refund_blocked_by_stale_open_shift(
    concurrent_client, concurrent_engine
):
    """旧营业日钱箱未关时，退款与销售一样被拒绝，不能继续退现金。"""
    from datetime import datetime, timedelta
    from sqlmodel import select
    from app.models import CashRegisterSession, OrderRefundRecord, _VENEZUELA_TZ

    oid, _a_id, _b_id, item_a_id = _seed_two_line_order(concurrent_engine)
    opened_at = (
        datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) - timedelta(days=1)
    ).strftime("%Y-%m-%d %H:%M:%S")
    with Session(concurrent_engine) as s:
        stale = CashRegisterSession(
            opened_at=opened_at,
            status="OPEN",
            opened_by="test_bot",
            operator="test_bot",
        )
        s.add(stale)
        s.commit()
        s.refresh(stale)
        stale_id = stale.id

    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={
            "refund_method": "Cash_USD",
            "items": [{"order_item_id": item_a_id, "quantity": 1}],
        },
    )
    assert res.status_code == 409, res.text
    assert "caja abierta" in res.json()["detail"]

    with Session(concurrent_engine) as s:
        assert s.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)
        ).first() is None


@pytest.mark.no_drawer
def test_non_cash_refund_does_not_need_open_shift(
    concurrent_client, concurrent_engine
):
    """卡/Pago Móvil 原路退款不动现金箱，无需开班。"""
    from sqlmodel import select
    from app.models import OrderRefundRecord, CashRegisterSession

    oid, _a_id, _b_id, item_a_id = _seed_two_line_order(concurrent_engine)
    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={
            "refund_method": "Pago_Movil",
            "items": [{"order_item_id": item_a_id, "quantity": 1}],
        },
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        record = s.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)
        ).one()
        assert record.shift_id is None
        assert s.exec(
            select(CashRegisterSession).where(
                CashRegisterSession.operator == "test_bot",
                CashRegisterSession.status == "OPEN",
            )
        ).first() is None


@pytest.mark.no_drawer
def test_non_cash_refund_allowed_with_stale_open_shift(
    concurrent_client, concurrent_engine
):
    """旧钱箱未关只阻塞现金退款；Pago Móvil 原路退款不动钱箱，仍可办理。"""
    from datetime import datetime, timedelta
    from sqlmodel import select
    from app.models import CashRegisterSession, OrderRefundRecord, _VENEZUELA_TZ

    oid, _a_id, _b_id, item_a_id = _seed_two_line_order(concurrent_engine)
    opened_at = (
        datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) - timedelta(days=1)
    ).strftime("%Y-%m-%d %H:%M:%S")
    with Session(concurrent_engine) as s:
        stale = CashRegisterSession(
            opened_at=opened_at,
            status="OPEN",
            opened_by="test_bot",
            operator="test_bot",
        )
        s.add(stale)
        s.commit()
        s.refresh(stale)
        stale_id = stale.id

    res = concurrent_client.post(
        f"/api/pos/orders/{oid}/refund",
        json={
            "refund_method": "Pago_Movil",
            "items": [{"order_item_id": item_a_id, "quantity": 1}],
        },
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        record = s.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id == oid)
        ).one()
        # 旧班次仍开着：非现金退款不阻塞，但退款要挂到该班次，否则班次
        # summary 永远看不到这笔退款（H3）。
        assert record.shift_id == stale_id


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
