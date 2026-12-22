from datetime import datetime

from app.models import Client, Order


def _credit_order(session, client, order_no, total, due_date):
    order = Order(
        order_no=order_no,
        client_id=client.id,
        client_name=client.name,
        operator="test",
        base_amount_usd=total,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=total,
        total_bs=total * 900,
        bcv_rate=900,
        payment_method="CREDITO",
        status="COMPLETED",
        payment_status="UNPAID",
        paid_amount_usd=0,
        paid_at_sale_usd=0,
        due_date=due_date,
        created_at=datetime(2026, 1, 1),
    )
    session.add(order)
    session.flush()
    return order


def test_collections_sorts_overdue_first_and_keeps_debt(client, session):
    overdue = Client(name="Overdue Co", client_code="C-OVER", debt=500, phone="04141234567")
    upcoming = Client(name="Upcoming Co", client_code="C-UP", debt=300, phone="04147654321")
    no_due = Client(name="No Due Co", client_code="C-NODUE", debt=100)
    clean = Client(name="Clean Co", client_code="C-CLEAN", debt=0)
    session.add_all([overdue, upcoming, no_due, clean])
    session.flush()

    _credit_order(session, overdue, "M-OVER-1", 500, datetime(2026, 2, 1))
    _credit_order(session, upcoming, "M-UP-1", 300, datetime(2026, 3, 10))
    session.commit()

    res = client.get("/api/clients/collections?as_of=2026-02-20")
    assert res.status_code == 200, res.text
    body = res.json()

    names = [row["client_name"] for row in body["items"]]
    assert names[:3] == ["Overdue Co", "Upcoming Co", "No Due Co"]  # 逾期优先，干净客户不出现

    by_name = {row["client_name"]: row for row in body["items"]}
    assert by_name["Overdue Co"]["status"] == "overdue"
    assert by_name["Overdue Co"]["max_overdue_days"] == 19
    assert by_name["Overdue Co"]["overdue_amount"] == 500
    assert by_name["Upcoming Co"]["status"] == "upcoming"
    assert by_name["Upcoming Co"]["next_due_date"] == "2026-03-10"
    assert by_name["No Due Co"]["status"] == "current"
    assert by_name["No Due Co"]["next_due_date"] is None

    assert body["client_count"] == 3
    assert body["overdue_client_count"] == 1
    assert body["total_debt"] == 900
    assert body["total_overdue"] == 500


def test_collections_hides_phone_without_pii_permission(client, session):
    from app.deps import Actor, get_current_actor
    from app.main import app

    debtor = Client(name="Sin PII", client_code="C-PII", debt=50, phone="04140001111")
    session.add(debtor)
    session.commit()

    def limited_actor():
        return Actor(username="cobranza", role="staff", permissions=["clients:view"])

    app.dependency_overrides[get_current_actor] = limited_actor
    try:
        body = client.get("/api/clients/collections").json()
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )

    assert body["phone_visible"] is False
    row = next(item for item in body["items"] if item["client_name"] == "Sin PII")
    assert row["phone"] == ""


def test_collections_rejects_bad_as_of(client):
    res = client.get("/api/clients/collections?as_of=2026-13-01")
    assert res.status_code == 400
