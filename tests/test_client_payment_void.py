"""客户回款作废 / 红冲：权限、欠款恢复、核销回滚、汇总排除与审计。"""

from datetime import date, datetime, timedelta, timezone

from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    AuditLog,
    CashMovement,
    CashRegisterSession,
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    OrderRefundRecord,
)
from app.services.shift_summary import compute_period_summary


def _utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _seed(engine, *, shift_id=None, amount=50.0, change=0.0, payment_method="CASH_OWNER_USD"):
    now_utc = _utc_now()
    with Session(engine) as session:
        client = Client(name="CLIENTE VOID TEST", client_code="C-VOID", debt=0.0)
        session.add(client)
        session.commit()
        session.refresh(client)

        allocated = round(amount - change, 2)
        order = Order(
            order_no="FAC-VOID-1",
            client_id=client.id,
            client_name=client.name,
            operator="qa",
            payment_method="Cash_USD",
            bcv_rate=100.0,
            total_usd=allocated,
            total_bs=allocated * 100.0,
            paid_amount_usd=allocated,
            paid_at_sale_usd=0.0,
            payment_status="PAID",
            status="COMPLETED",
            created_at=now_utc,
        )
        session.add(order)
        session.commit()
        session.refresh(order)

        payment = ClientPaymentRecord(
            client_id=client.id,
            client_name=client.name,
            amount_usd=amount,
            payment_method=payment_method,
            reference_no="REC-VOID-1",
            operator="qa",
            bcv_rate=100.0,
            original_currency="USD",
            original_amount=amount,
            change_usd=change,
            shift_id=shift_id,
            timestamp=now_utc,
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)

        session.add(
            ClientPaymentAllocation(
                payment_id=payment.id,
                order_id=order.id,
                amount_usd=allocated,
                effective_date=date(2026, 11, 12),
            )
        )
        session.commit()
        return client.id, order.id, payment.id


def test_void_payment_restores_debt_order_and_excludes_from_ledgers(
    client, session: Session
):
    client_id, order_id, payment_id = _seed(session.get_bind())

    res = client.post(
        f"/api/clients/payments/{payment_id}/void",
        json={"reason": "cobro duplicado"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["restored_debt_usd"] == 50.0
    assert body["remaining_debt"] == 50.0

    session.expire_all()
    payment = session.get(ClientPaymentRecord, payment_id)
    order = session.get(Order, order_id)
    client_row = session.get(Client, client_id)
    assert payment.voided_at is not None
    assert payment.voided_by == "test_bot"
    assert payment.void_reason == "cobro duplicado"
    assert order.paid_amount_usd == 0.0
    assert order.payment_status == "UNPAID"
    assert client_row.debt == 50.0

    audit = session.exec(
        select(AuditLog).where(AuditLog.action == "VOID_CLIENT_PAYMENT")
    ).all()
    assert len(audit) == 1
    assert "cobro duplicado" in audit[0].details
    assert "FAC-VOID-1" in (audit[0].after_json or "")

    # 全局流水仍显示原行，但标记作废且不再影响余额/合计。
    movements = client.get("/api/clients/movements").json()
    pay_row = next(i for i in movements["items"] if i["type"] == "CLIENT_REPAYMENT")
    assert pay_row["voided"] is True
    assert pay_row["status"] == "VOIDED"
    assert pay_row["balance_change_usd"] == 0.0
    assert pay_row["void_reason"] == "cobro duplicado"
    assert movements["totals"]["payments_usd"] == 0.0

    # 客户对账单流水与档案欠款重新对平。
    statement = client.get(f"/api/clients/{client_id}/statement-data").json()
    assert statement["closing_balance_usd"] == 50.0
    assert statement["stored_debt_usd"] == 50.0
    assert statement["balance_difference_usd"] == 0.0
    tx = next(t for t in statement["transactions"] if t["type"] == "CLIENT_REPAYMENT")
    assert tx["voided"] is True
    assert tx["balance_change_usd"] == 0.0

    # 移动端历史回款接口仍然返回原行，并带作废字段用于展示「已作废」。
    history = client.get(f"/api/clients/{client_id}/payments").json()
    assert len(history) == 1
    assert history[0]["voided_at"] is not None
    assert history[0]["void_reason"] == "cobro duplicado"

    # 统一收款流水 / 移动现金台账不再计入作废回款。
    collections = client.get("/api/dashboard/collections?limit=50").json()
    assert not any(row["id"] == f"cobro-{payment_id}" for row in collections["items"])
    cash = client.get("/api/mobile/payments/cash-ledger?days=90").json()
    assert cash["usd_total"] == 0.0
    assert len(cash["entries"]) == 1
    assert cash["entries"][0]["voided"] is True

    # 重复作废应拒绝且不再恢复第二次。
    again = client.post(
        f"/api/clients/payments/{payment_id}/void",
        json={"reason": "otra vez"},
    )
    assert again.status_code == 409
    session.expire_all()
    assert session.get(Client, client_id).debt == 50.0


def test_void_payment_requires_admin(client, session: Session):
    client_id, _order_id, payment_id = _seed(session.get_bind())
    previous = app.dependency_overrides[get_current_actor]
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier", permissions=["fiado:pay", "clients:view"]
    )
    try:
        res = client.post(
            f"/api/clients/payments/{payment_id}/void",
            json={"reason": "sin permiso"},
        )
        assert res.status_code == 403
    finally:
        app.dependency_overrides[get_current_actor] = previous

    session.expire_all()
    payment = session.get(ClientPaymentRecord, payment_id)
    assert payment.voided_at is None
    assert session.get(Client, client_id).debt == 0.0


def test_void_payment_reverts_change_movement_and_shift_totals(client, session: Session):
    shift = CashRegisterSession(
        opened_at=datetime.now().replace(microsecond=0),
        operator="test_bot",
        opened_by="test_bot",
        status="OPEN",
        bcv_rate_snapshot=36.5,
        opening_float_usd=100.0,
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)

    client_id, order_id, payment_id = _seed(
        session.get_bind(),
        shift_id=shift.id,
        amount=50.0,
        change=10.0,
        payment_method="Cash_USD",
    )
    session.add(
        CashMovement(
            shift_id=shift.id,
            movement_type="CASH_OUT",
            amount=10.0,
            currency="USD",
            exchange_rate=100.0,
            reference=f"VUELTO PAGO {payment_id}",
            notes="Vuelto de prueba",
            created_by="test_bot",
        )
    )
    session.commit()

    window_start = datetime.now().replace(microsecond=0) - timedelta(minutes=5)
    window_end = datetime.now().replace(microsecond=0) + timedelta(minutes=5)
    before = compute_period_summary(
        session,
        start_ve=window_start,
        end_ve=window_end,
        fallback_rate=36.5,
        shift_id=shift.id,
        opening_float_usd=100.0,
    )
    assert before["summary"]["total_repaid_usd"] == 50.0
    assert before["expected_cash_drawer"]["cashUsd"] == 140.0

    res = client.post(
        f"/api/clients/payments/{payment_id}/void",
        json={"reason": "monto mal registrado"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["restored_debt_usd"] == 40.0

    session.expire_all()
    session.refresh(shift)
    after = compute_period_summary(
        session,
        start_ve=window_start,
        end_ve=window_end,
        fallback_rate=36.5,
        shift_id=shift.id,
        opening_float_usd=100.0,
    )
    assert after["summary"]["total_repaid_usd"] == 0.0
    assert after["expected_cash_drawer"]["cashUsd"] == 100.0
    leftover = session.exec(
        select(CashMovement).where(CashMovement.reference == f"VUELTO PAGO {payment_id}")
    ).all()
    assert leftover == []
    order = session.get(Order, order_id)
    assert order.paid_amount_usd == 0.0
    assert order.payment_status == "UNPAID"


def test_void_payment_blocked_when_allocated_order_has_refund(client, session: Session):
    client_id, order_id, payment_id = _seed(session.get_bind())
    with Session(session.get_bind()) as s:
        s.add(
            OrderRefundRecord(
                order_id=order_id,
                client_id=client_id,
                refund_amount_usd=5.0,
                returned_paid_usd=0.0,
                reversed_debt_usd=5.0,
                created_by="qa",
                created_at=_utc_now(),
            )
        )
        s.commit()

    res = client.post(
        f"/api/clients/payments/{payment_id}/void",
        json={"reason": "revisar devolucion"},
    )
    assert res.status_code == 409
    session.expire_all()
    assert session.get(ClientPaymentRecord, payment_id).voided_at is None
    assert session.get(Client, client_id).debt == 0.0