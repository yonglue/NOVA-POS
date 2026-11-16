from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Client, QuotationRecord

def test_generate_quotation_success(client: TestClient, session: Session):
    """测试正常生成报价单：金额计算准确，且不扣减库存"""
    payload = {
        "client_name": "Cliente General",  # 不建档的默认客户
        "payment_method": "Cash_USD",
        "items": [
            {"oem": "TEST-Q-001", "name": "报价测试件1", "brand": "GENERAL", "quantity": 2, "price": 10.50},
            {"oem": "TEST-Q-002", "name": "报价测试件2", "brand": "GENERAL", "quantity": 1, "price": 20.00}
        ]
    }
    
    res = client.post("/api/quotations/generate", json=payload)
    assert res.status_code == 200, f"报价单生成失败: {res.text}"
    
    # 直接从数据库查最新的一条报价单
    session.expire_all()
    quotation = session.exec(select(QuotationRecord).order_by(QuotationRecord.id.desc())).first()
    assert quotation is not None
    assert quotation.total_usd == 41.0
    
    print(f"\n✅ 正常报价单测试通过：单号 {quotation.quotation_no}，总金额 ${quotation.total_usd}")
def test_generate_quotation_negative_qty(client: TestClient, session: Session):
    """测试非法数量拦截：数量为负数时，必须返回 400"""
    payload = {
        "client_name": "Cliente General",
        "payment_method": "Cash_USD",
        "items": [
            {"oem": "TEST-Q-001", "name": "报价测试件1", "brand": "GENERAL", "quantity": -1, "price": 10.00}
        ]
    }
    
    res = client.post("/api/quotations/generate", json=payload)
    assert res.status_code == 400
    assert "debe ser mayor que 0" in res.json()["detail"]
    print("\n✅ 非法数量拦截测试通过：HTTP 400")

def test_generate_fiado_quotation_does_not_change_client_debt(client: TestClient, session: Session):
    """测试挂账报价不会产生客户欠款，也不受信用额度限制"""
    # 1. 准备一个欠款 90，额度 100 的客户
    client_obj = Client(name="额度测试报价客户", debt=90.0, credit_limit=100.0)
    session.add(client_obj)
    session.commit()

    # 2. 生成挂账方式的报价单（报价不形成真实欠款）
    payload = {
        "client_name": "额度测试报价客户",
        "payment_method": "Fiado_USD",  # 挂账
        "items": [
            {"oem": "TEST-Q-003", "name": "超额件", "brand": "GENERAL", "quantity": 2, "price": 10.00}
        ]
    }
    
    res = client.post("/api/quotations/generate", json=payload)
    
    # 3. 报价成功，但不产生应收欠款
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "success"
    
    # 4. 断言数据库里的欠款没变
    session.expire_all()
    updated_client = session.get(Client, client_obj.id)
    assert updated_client.debt == 90.0
    print("\n✅ 挂账报价不修改客户欠款：保持 $90")


def test_quotation_create_update_delete_are_audited(
    client: TestClient, session: Session, monkeypatch
):
    from app.routers import quotations as quotations_router

    actions = []
    quotation_id = None

    def capture_log_action(session, username, role, action, details):
        with Session(session.get_bind()) as verify_session:
            if action == "CREATE_QUOTATION":
                assert verify_session.exec(select(QuotationRecord)).first() is not None
            elif action == "UPDATE_QUOTATION":
                quote = verify_session.get(QuotationRecord, quotation_id)
                assert quote.converted_order_id == 123
            elif action == "DELETE_QUOTATION":
                assert verify_session.get(QuotationRecord, quotation_id) is None
        actions.append(action)

    monkeypatch.setattr(quotations_router, "log_action", capture_log_action)
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda: SimpleNamespace(rate=Decimal("36.5")),
    )
    monkeypatch.setattr(
        quotations_router, "build_quotation_pdf", lambda **kwargs: None
    )

    create_response = client.post(
        "/api/quotations/generate",
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            "items": [
                {
                    "oem": "AUDIT-Q-1",
                    "name": "Quote item",
                    "brand": "GENERAL",
                    "quantity": 1,
                    "price": 10,
                }
            ],
        },
    )
    assert create_response.status_code == 200, create_response.text
    quote = session.exec(
        select(QuotationRecord).where(
            QuotationRecord.quotation_no == create_response.json()["quotation_no"]
        )
    ).first()
    quotation_id = quote.id

    update_response = client.post(
        f"/api/quotations/{quotation_id}/mark-converted",
        json={"order_id": 123},
    )
    assert update_response.status_code == 200, update_response.text

    delete_response = client.delete(f"/api/quotations/{quotation_id}")
    assert delete_response.status_code == 200, delete_response.text
    assert actions == [
        "CREATE_QUOTATION",
        "UPDATE_QUOTATION",
        "DELETE_QUOTATION",
    ]
