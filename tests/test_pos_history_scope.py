"""销售历史范围、客户 PII、退款与审计门禁回归。"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import Client, Order, OrderItem, _VENEZUELA_TZ


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def _order(
    session: Session,
    order_no: str,
    operator: str,
    client_id: int,
    total: float,
    *,
    client_rif: str | None = None,
    address: str | None = None,
    client_ref: str | None = None,
    payment_status: str = "PAID",
    paid_amount: float = 0.0,
    due_date: datetime | None = None,
) -> Order:
    order = Order(
        order_no=order_no,
        client_id=client_id,
        client_name="Cliente QA",
        operator=operator,
        payment_method="Cash_USD",
        total_usd=total,
        total_bs=total * 10,
        bcv_rate=10,
        base_amount_usd=total,
        status="COMPLETED",
        payment_status=payment_status,
        paid_amount_usd=paid_amount,
        due_date=due_date,
        client_rif=client_rif,
        delivery_address=address,
        client_ref=client_ref,
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def _seed(session: Session) -> tuple[int, int]:
    client = Client(name="Cliente QA", phone="0414-000-0000")
    session.add(client)
    session.commit()
    session.refresh(client)
    own = _order(
        session,
        "QA-OWN-1",
        "cajero1",
        client.id,
        10.0,
        client_rif="V-12345678",
        address="Av. Principal",
        client_ref="REF-1",
    )
    other = _order(session, "QA-OTHER-1", "cajero2", client.id, 20.0)
    return own.id, other.id


def test_sales_history_is_operator_scoped_and_pii_masked(
    client: TestClient, session: Session
):
    _seed(session)
    _act_as(Actor("cajero1", "cashier", ["pos:access", "pos:checkout"]))

    response = client.get("/api/pos/orders")
    assert response.status_code == 200
    rows = response.json()
    assert [row["orderId"] for row in rows] == ["QA-OWN-1"]
    assert rows[0]["client_rif"] is None
    assert rows[0]["delivery_address"] is None
    assert rows[0]["client_ref"] is None

    page = client.get("/api/pos/orders/paginated?page=1&page_size=20").json()
    assert page["total"] == 1
    assert page["items"][0]["client_phone"] is None
    assert page["items"][0]["client_rif"] is None
    assert page["today_stats"]["sales"] == 10.0
    assert page["today_stats"]["count"] == 1


def test_sales_history_all_and_pii_permissions_unlock_rows(
    client: TestClient, session: Session
):
    _seed(session)
    _act_as(
        Actor(
            "gerente",
            "manager",
            ["pos:access", "sales:history_all", "clients:pii"],
        )
    )

    response = client.get("/api/pos/orders")
    assert response.status_code == 200
    rows = response.json()
    assert {row["orderId"] for row in rows} == {"QA-OWN-1", "QA-OTHER-1"}
    own = next(row for row in rows if row["orderId"] == "QA-OWN-1")
    assert own["client_rif"] == "V-12345678"
    assert own["delivery_address"] == "Av. Principal"
    assert own["client_ref"] == "REF-1"

    page = client.get("/api/pos/orders/paginated?page=1&page_size=20").json()
    assert page["total"] == 2
    assert page["today_stats"]["sales"] == 30.0
    assert page["items"][0]["client_phone"] == "0414-000-0000"


def test_refund_requires_pos_refund_before_order_lookup(
    client: TestClient, session: Session
):
    order_id, _ = _seed(session)
    _act_as(Actor("cajero1", "cashier", ["pos:access", "pos:checkout"]))
    assert client.post(f"/api/pos/orders/{order_id}/refund", json={}).status_code == 403

    _act_as(Actor("gerente", "manager", ["pos:access", "pos:refund"]))
    # 岗位通过后，仍需要管理员密码这一道红线。
    response = client.post(f"/api/pos/orders/{order_id}/refund", json={})
    assert response.status_code == 403
    assert "ADMIN" in response.text or "admin" in response.text.lower()


def test_audit_view_and_export_are_super_admin_only(client: TestClient):
    _act_as(Actor("gerente", "manager", ["users:manage"]))
    assert client.get("/api/audit-logs").status_code == 403
    assert client.get("/api/export/audit-logs?format=csv&lang=es").status_code == 403

    # audit:view 已从前端权限颗粒移除；即使旧账号还带着它，也不能再读审计。
    _act_as(Actor("gerente", "manager", ["audit:view"]))
    assert client.get("/api/audit-logs").status_code == 403
    assert client.get("/api/export/audit-logs?format=csv&lang=es").status_code == 403

    # 普通 admin 也不行，只有 super_admin 角色放行。
    _act_as(Actor("admin", "admin", ["*"]))
    assert client.get("/api/audit-logs").status_code == 403
    assert client.get("/api/export/audit-logs?format=csv&lang=es").status_code == 403

    _act_as(Actor("superadmin", "super_admin", ["*"]))
    assert client.get("/api/audit-logs").status_code == 200
    assert client.get("/api/export/audit-logs?format=csv&lang=es").status_code == 200


def test_sales_history_exposes_due_date_and_overdue_days(
    client: TestClient, session: Session
):
    customer = Client(name="Cliente Vencido")
    session.add(customer)
    session.commit()
    session.refresh(customer)
    due = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) - timedelta(days=1)
    _order(
        session,
        "QA-DUE-1",
        "cajero1",
        customer.id,
        50.0,
        payment_status="PARTIAL",
        paid_amount=20.0,
        due_date=due,
    )
    other_customer = Client(name="Otro Cliente")
    session.add(other_customer)
    session.commit()
    session.refresh(other_customer)
    _order(session, "QA-OTHER-CLIENT", "cajero2", other_customer.id, 15.0)
    _act_as(Actor("cajero1", "cashier", ["pos:access"]))
    page = client.get(
        f"/api/pos/orders/paginated?client_id={customer.id}&page=1&page_size=20"
    ).json()
    assert page["total"] == 1
    row = next(item for item in page["items"] if item["orderId"] == "QA-DUE-1")
    assert row["due_date"] == due.strftime("%Y-%m-%d")
    assert row["unpaid_usd"] == 30.0
    assert row["overdue_days"] >= 1


def test_paginated_status_filters_are_exact_and_refunds_reduce_balance(
    client: TestClient, session: Session
):
    customer = Client(name="Cliente Filtros")
    session.add(customer)
    session.commit()
    session.refresh(customer)

    unpaid = _order(
        session, "QA-FILTER-UNPAID", "gerente", customer.id, 50.0,
        payment_status="UNPAID", paid_amount=0.0,
    )
    partial = _order(
        session, "QA-FILTER-PARTIAL", "gerente", customer.id, 100.0,
        payment_status="PARTIAL", paid_amount=40.0,
    )
    paid = _order(
        session, "QA-FILTER-PAID", "gerente", customer.id, 30.0,
        payment_status="PAID", paid_amount=30.0,
    )
    partial_refund = _order(
        session, "QA-FILTER-PARTIAL-REFUND", "gerente", customer.id, 100.0,
        payment_status="PARTIAL", paid_amount=60.0,
    )
    full_refund = _order(
        session, "QA-FILTER-FULL-REFUND", "gerente", customer.id, 80.0,
        payment_status="UNPAID", paid_amount=0.0,
    )
    session.add(OrderItem(
        order_id=partial_refund.id, code="QA-PR-1", name="Pieza parcial",
        quantity=1, price_usd=100.0, subtotal_usd=100.0, refunded_amount_usd=20.0,
    ))
    full_refund.status = "REFUNDED"
    session.add(OrderItem(
        order_id=full_refund.id, code="QA-FR-1", name="Pieza devuelta",
        quantity=1, price_usd=80.0, subtotal_usd=80.0, refunded_amount_usd=80.0,
    ))
    session.add(partial_refund)
    session.add(full_refund)
    session.commit()

    _act_as(Actor("gerente", "manager", ["pos:access", "sales:history_all"]))

    def listed(status: str) -> list[str]:
        response = client.get(
            f"/api/pos/orders/paginated?status={status}&page=1&page_size=50"
        )
        assert response.status_code == 200
        return [row["orderId"] for row in response.json()["items"]]

    assert listed("UNPAID") == ["QA-FILTER-UNPAID"]
    assert set(listed("PARTIAL")) == {"QA-FILTER-PARTIAL", "QA-FILTER-PARTIAL-REFUND"}
    assert listed("PAID") == ["QA-FILTER-PAID"]
    assert listed("REFUNDED") == ["QA-FILTER-FULL-REFUND"]

    page = client.get("/api/pos/orders/paginated?page=1&page_size=50").json()
    assert page["status_counts"] == {
        "ALL": 5,
        "UNPAID": 1,
        "PARTIAL": 2,
        "PAID": 1,
        "REFUNDED": 1,
    }
    by_no = {row["orderId"]: row for row in page["items"]}
    assert by_no["QA-FILTER-PARTIAL-REFUND"]["unpaid_usd"] == 20.0
    assert by_no["QA-FILTER-PARTIAL-REFUND"]["refundedAmountUsd"] == 20.0
    assert by_no["QA-FILTER-PARTIAL-REFUND"]["refund_status"] == "PARTIAL"
    assert by_no["QA-FILTER-FULL-REFUND"]["unpaid_usd"] == 0.0
    assert by_no["QA-FILTER-FULL-REFUND"]["refund_status"] == "FULL"
    assert by_no["QA-FILTER-FULL-REFUND"]["overdue_days"] == 0
    assert page["today_stats"]["pending"] == 3


def test_paginated_period_sales_excludes_refunded_and_partial_refunds(
    client: TestClient, session: Session
):
    """顶部销售额：整单退款不计入，部分退款按退款后的净额计入。"""
    own_id, _ = _seed(session)
    _act_as(Actor("cajero1", "cashier", ["pos:access", "pos:checkout", "sales:history_all"]))

    own = session.get(Order, own_id)
    own.status = "REFUNDED"
    session.add(own)

    partial = _order(session, "QA-PARTIAL-1", "cajero1", own.client_id, 30.0)
    session.add(OrderItem(
        order_id=partial.id,
        code="QA-PARTIAL-编码",
        name="Producto parcial",
        quantity=1,
        base_quantity=1,
        price_usd=30.0,
        subtotal_usd=30.0,
        refunded_quantity=1,
        refunded_base_quantity=1,
        refunded_amount_usd=12.5,
    ))
    session.commit()

    page = client.get("/api/pos/orders/paginated?page=1&page_size=20").json()
    # 10 元整单退款排除；另一单 20 元照常计入；30 元部分退款扣 12.5 后为 17.5。
    assert page["today_stats"]["sales"] == 37.5
    assert page["today_stats"]["count"] == 2
