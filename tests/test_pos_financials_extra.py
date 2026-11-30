"""POS 资金路径的补充测试。

覆盖 `pos.py` 里此前没有自动化保护的 3 段分支：
1. 挂账结账：写 `Client.debt`（核心资金路径，写错就是客户欠款数据错）
2. 挂账客户不存在：应 400，不能静默创建无主欠款
3. 同一 OEM 多品牌歧义：应 400，不能随便扣一个品牌的库存
"""
from sqlmodel import Session
from app.models import Product, Client, Order


def _create_part(engine, oem="POS-FIN", brand="GENERAL", stock=10, price=100.0):
    with Session(engine) as s:
        p = Product(oem=oem, name="资金测试件", brand=brand,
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


def _payload(oem="POS-FIN", brand="GENERAL", qty=1, price=100.0,
             payment_method="Cash_USD", client_name="Cliente General",
             sale_mode="mayor"):
    return {
        "client_name": client_name,
        "items": [{"oem": oem, "name": "资金测试件", "brand": brand,
                   "quantity": qty, "price": price}],
        "payment_method": payment_method,
        "sale_mode": sale_mode,
        "bcv_rate": 100.0,
        "igtf_amount": 0.0,
        "payment_splits": None,
    }


def test_debt_payment_updates_client_debt(concurrent_client, concurrent_engine):
    """挂账结账：Client.debt 必须增加，订单状态 UNPAID、paid_amount=0。"""
    _create_part(concurrent_engine, oem="POS-DEBT")
    cid = _create_client(concurrent_engine, name="Cliente Fiado Test", credit_limit=1000.0)

    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-DEBT", payment_method="Fiado",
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
    _create_part(concurrent_engine, oem="POS-DEBT-NOCLIENT")
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-DEBT-NOCLIENT",
                                               payment_method="Fiado",
                                               client_name="Cliente No Existe"))
    assert res.status_code == 400, res.text
    # 订单不应被创建
    with Session(concurrent_engine) as s:
        orders = s.exec(
            __import__("sqlmodel").select(Order).where(Order.client_name == "Cliente No Existe")
        ).all()
        assert len(orders) == 0


def test_ambiguous_oem_without_brand_rejected(concurrent_client, concurrent_engine):
    """同一 OEM 有多个品牌，且未指定 brand → 400（不能随便扣一个）。"""
    _create_part(concurrent_engine, oem="POS-AMBIG", brand="BRAND-A")
    _create_part(concurrent_engine, oem="POS-AMBIG", brand="BRAND-B")

    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-AMBIG", brand=""))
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
        part = Product(oem="POS-REFUND-DEBT", name="挂账退款测试",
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
            order_id=oid, part_id=pid, oem="POS-REFUND-DEBT", name="挂账退款测试",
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
    })
    assert res.status_code == 400, res.text

    session.expire_all()
    assert abs(session.get(Supplier, sid).debt_usd - 50.0) < 0.01


def test_detal_rejects_credit_sale(concurrent_client, concurrent_engine):
    """Detal 是零售现结：直接调 API 造挂账单也必须被拒绝，且不扣库存/不增欠款。"""
    _create_part(concurrent_engine, oem="POS-DETAL-GUARD", stock=5)
    cid = _create_client(concurrent_engine, name="Cliente Detal Guard", credit_limit=1000.0)

    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(
            oem="POS-DETAL-GUARD",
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
            __import__("sqlmodel").select(Product).where(Product.oem == "POS-DETAL-GUARD")
        ).one()
        assert abs(client.debt) < 0.01, f"Detal 不应增加欠款，实际 {client.debt}"
        assert part.stock == 5, f"Detal 拒单后库存应回滚，实际 {part.stock}"
        orders = s.exec(
            __import__("sqlmodel").select(Order).where(Order.client_id == cid)
        ).all()
        assert not orders, f"Detal 拒单不应落任何订单，实际 {len(orders)} 张"
