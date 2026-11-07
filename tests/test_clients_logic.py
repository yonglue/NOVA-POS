from datetime import datetime
from sqlmodel import Session, select
from app.models import Client, Order

def test_create_client_api(concurrent_client):
    # 1. 合法数据
    payload = {
        "name": "Test Client",
        "phone": "+58 412-1234567",
        "rif_or_cedula": "V-12345678"
    }
    res = concurrent_client.post("/api/clients", json=payload)
    assert res.status_code == 200
    assert res.json().get("name") == "Test Client", f"Bad response: {res.json()}"

    # 2. 非法手机号
    res = concurrent_client.post("/api/clients", json={"name": "Bad1", "phone": "abc"})
    assert res.status_code == 400

    # 3. 非法 RIF
    res = concurrent_client.post("/api/clients", json={"name": "Bad2", "rif_or_cedula": "1234"})
    assert res.status_code == 400

def test_client_repay_fifo(concurrent_client, concurrent_engine, monkeypatch):
    # 汇率打桩
    monkeypatch.setattr("app.routers.clients.get_local_rate", lambda: 100.0)

    with Session(concurrent_engine) as session:
        c = Client(name="FIFO", debt=100.0)
        session.add(c)
        session.commit()
        session.refresh(c)

        # 订单1：总额 50，已付 0（未付 50）
        o1 = Order(order_no="O1", client_name="FIFO", client_id=c.id, operator="U", 
                   total_usd=50.0, total_bs=5000.0, bcv_rate=100.0, payment_method="Fiado", 
                   status="COMPLETED", payment_status="PARTIAL", paid_amount_usd=0.0, created_at=datetime.now())
        # 订单2：总额 60，已付 10（未付 50）
        o2 = Order(order_no="O2", client_name="FIFO", client_id=c.id, operator="U", 
                   total_usd=60.0, total_bs=6000.0, bcv_rate=100.0, payment_method="Fiado", 
                   status="COMPLETED", payment_status="PARTIAL", paid_amount_usd=10.0, created_at=datetime.now())
        session.add_all([o1, o2])
        session.commit()

    # 发起还款 60 USD
    res = concurrent_client.post("/api/clients/repay", json={"client_name": "FIFO", "amount_paid": 60.0, "currency": "USD"})
    assert res.status_code == 200

    with Session(concurrent_engine) as session:
        # 客户总欠款 100 - 60 = 40
        c_db = session.exec(select(Client).where(Client.name == "FIFO")).first()
        assert c_db.debt == 40.0

        # FIFO：订单 1 应该被全额结清（50），订单 2 付了剩下的 10（总共 20）
        o1_db = session.exec(select(Order).where(Order.order_no == "O1")).first()
        assert o1_db.payment_status == "PAID"
        assert o1_db.paid_amount_usd == 50.0

        o2_db = session.exec(select(Order).where(Order.order_no == "O2")).first()
        assert o2_db.payment_status == "PARTIAL"
        assert o2_db.paid_amount_usd == 20.0  # 原有 10 + 还款 10
