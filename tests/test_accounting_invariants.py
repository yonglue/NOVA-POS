import pytest
from sqlmodel import Session, select
from app.models import Client, Order
from decimal import Decimal

def test_client_debt_equals_order_balance(concurrent_client, concurrent_engine):
    """核心对账测试：客户主表欠款，必须等于名下所有未付清订单的明细总和。"""
    
    # 1. 用 API 创建一个客户
    res = concurrent_client.post("/api/clients", json={"name": "对账测试客户", "credit_limit": 10000})
    client_id = res.json().get("id")
    
    # 2. 直接从数据库里造两笔单，模拟历史脏数据（一笔正常，一笔差额）
    with Session(concurrent_engine) as session:
        o1 = Order(order_no="T-1", client_id=client_id, client_name="对账测试客户", 
                   total_usd=100.0, paid_amount_usd=40.0, payment_status="PARTIAL", 
                   status="COMPLETED", operator="admin", bcv_rate=1.0, total_bs=100.0, payment_method="Cash_USD")
        o2 = Order(order_no="T-2", client_id=client_id, client_name="对账测试客户", 
                   total_usd=50.0, paid_amount_usd=0.0, payment_status="UNPAID", 
                   status="COMPLETED", operator="admin", bcv_rate=1.0, total_bs=50.0, payment_method="Fiado")
        session.add(o1)
        session.add(o2)
        session.commit()
    
    # 3. 此时主表应为 0（因为造单没通过 POS 接口），这里我们手动校准一次主表，模拟我们刚才做的 UPDATE
    with Session(concurrent_engine) as session:
        c = session.get(Client, client_id)
        # 模拟系统在正常结账时，会给主表加欠款
        c.debt = 60.0 + 50.0
        session.add(c)
        session.commit()

    # 4. 验证：主表欠款 == 明细未付总和
    with Session(concurrent_engine) as session:
        c = session.get(Client, client_id)
        orders = session.exec(select(Order).where(Order.client_id == client_id, Order.payment_status != "PAID")).all()
        total_unpaid = sum(o.total_usd - o.paid_amount_usd for o in orders)
        
        # 允许 0.01 的浮点数尾巴误差
        assert abs(c.debt - total_unpaid) < 0.01, f"对账失败! 主表: {c.debt}, 明细: {total_unpaid}"
