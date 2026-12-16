from datetime import datetime
from sqlmodel import Session
from app.deps import Actor, get_current_actor
from app.main import app
from app.models import Client, ClientPaymentRecord, Order

def test_download_client_statement_pdf(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        c = Client(name="PDF Client", phone="12345678")
        s.add(c)
        s.commit()
        s.refresh(c)
        
        o = Order(order_no="O1", client_name="PDF Client", client_id=c.id, operator="U", 
                  total_usd=50.0, total_bs=5000.0, bcv_rate=100.0, payment_method="Cash_USD", 
                  status="COMPLETED", payment_status="PAID", created_at=datetime.now())
        s.add(o)
        s.commit()
        cid = c.id

    # 1. 请求 PDF
    res = concurrent_client.get(f"/api/clients/{cid}/statement")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    # 检查返回的字节流是否是合法的 PDF 文件头
    assert res.content.startswith(b"%PDF")

    # 2. 客户不存在时应 404
    res = concurrent_client.get("/api/clients/99999/statement")
    assert res.status_code == 404


def test_client_statement_requires_pii(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        c = Client(name="PII Statement Client", phone="0414-9999999",
                   rif_or_cedula="J-99999999-9", address="Calle PII")
        s.add(c)
        s.commit()
        s.refresh(c)
        cid = c.id

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier",
        permissions=["clients:view", "sales:history_all", "financial:view"],
    )
    try:
        assert concurrent_client.get(f"/api/clients/{cid}/statement").status_code == 403
        assert concurrent_client.get(f"/api/clients/{cid}/statement-image").status_code == 403
        data = concurrent_client.get(f"/api/clients/{cid}/statement-data")
        assert data.status_code == 200
        assert "0414-9999999" not in data.text
        assert "J-99999999-9" not in data.text
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )


def test_client_payments_endpoint(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        c = Client(name="Payments Client")
        s.add(c)
        s.commit()
        s.refresh(c)
        s.add(
            ClientPaymentRecord(
                client_id=c.id,
                client_name=c.name,
                amount_usd=12.5,
                payment_method="Cash_USD",
                notes="new",
            )
        )
        # 旧数据可能只按名字关联，也要返回。
        s.add(
            ClientPaymentRecord(
                client_id=None,
                client_name=c.name,
                amount_usd=7.5,
                payment_method="Cash_BS",
                notes="legacy",
            )
        )
        s.commit()
        cid = c.id

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier", permissions=["clients:view"]
    )
    try:
        res = concurrent_client.get(f"/api/clients/{cid}/payments")
        assert res.status_code == 200
        rows = res.json()
        assert len(rows) == 2
        assert {row["notes"] for row in rows} == {"new", "legacy"}
        assert concurrent_client.get("/api/clients/99999/payments").status_code == 404
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )
