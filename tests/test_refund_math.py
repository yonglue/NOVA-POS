"""退款金额拆分：部分退数量时 IGTF 不能整行退掉。"""

from datetime import datetime
from decimal import Decimal

from sqlmodel import Session, select

from app.models import Order, OrderItem, OrderRefundLine, OrderRefundRecord, _VENEZUELA_TZ
from app.services.refund_math import refund_breakdown


def test_partial_line_refund_prorates_igtf(session: Session):
    order = Order(
        order_no="FAC-REF-MATH",
        client_name="Cliente QA",
        operator="qa",
        payment_method="Cash_USD",
        total_usd=119.0,
        total_bs=1190.0,
        bcv_rate=10.0,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        igtf_amount_usd=3.0,
        status="COMPLETED",
        payment_status="PAID",
        sales_channel="fiscal",
        document_kind="FISCAL_INVOICE",
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    item = OrderItem(
        order_id=order.id,
        code="REF-MATH-1",
        name="Producto",
        quantity=2,
        price_usd=58.0,
        subtotal_usd=116.0,
        base_subtotal_usd=100.0,
        tax_subtotal_usd=16.0,
        cost_price_usd=20.0,
        tax_rate=0.16,
    )
    session.add(item)
    session.commit()
    session.refresh(item)

    refund = OrderRefundRecord(
        order_id=order.id,
        refund_amount_usd=58.0,
        returned_paid_usd=58.0,
        reversed_debt_usd=0.0,
        created_by="qa",
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    session.add(refund)
    session.commit()
    session.refresh(refund)
    session.add(
        OrderRefundLine(
            refund_id=refund.id,
            order_item_id=item.id,
            code=item.code,
            name=item.name,
            quantity=1,
            base_quantity=1,
            amount_usd=58.0,
        )
    )
    session.commit()

    record = session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.id == refund.id)
    ).one()
    parts = refund_breakdown(session, [record])
    # 整单 IGTF 3，退一半数量只能退 1.5。
    assert parts["igtf"] == Decimal("1.50")
    assert parts["base"] + parts["tax"] == Decimal("56.50")
    assert parts["base"] == Decimal("48.71")
    assert parts["tax"] == Decimal("7.79")
