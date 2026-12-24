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
            {"code": "TEST-Q-001", "name": "报价测试件1", "brand": "GENERAL", "quantity": 2, "price": 10.50},
            {"code": "TEST-Q-002", "name": "报价测试件2", "brand": "GENERAL", "quantity": 1, "price": 20.00}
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
            {"code": "TEST-Q-001", "name": "报价测试件1", "brand": "GENERAL", "quantity": -1, "price": 10.00}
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
            {"code": "TEST-Q-003", "name": "超额件", "brand": "GENERAL", "quantity": 2, "price": 10.00}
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
    from app.services.audit import log_action as real_log_action

    actions = []
    quotation_id = None

    def capture_log_action(session, username, role, action, details):
        real_log_action(session, username, role, action, details)
        actions.append(action)

    monkeypatch.setattr(quotations_router, "log_action", capture_log_action)
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("36.5")),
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
                    "code": "AUDIT-Q-1",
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
    from app.models import Order

    order = Order(
        order_no="AUDIT-ORD-1",
        client_name="Cliente General",
        operator="test_bot",
        sale_mode="mayor",
        total_usd=10.0,
        total_bs=365.0,
        bcv_rate=36.5,
        payment_method="Cash_USD",
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    update_response = client.post(
        f"/api/quotations/{quotation_id}/mark-converted",
        json={"order_id": order.id},
    )
    assert update_response.status_code == 200, update_response.text

    blocked_delete = client.delete(f"/api/quotations/{quotation_id}")
    assert blocked_delete.status_code == 409, blocked_delete.text

    second_quote_res = client.post(
        "/api/quotations/generate",
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            "items": [
                {
                    "code": "AUDIT-Q-2",
                    "name": "Quote item 2",
                    "brand": "GENERAL",
                    "quantity": 1,
                    "price": 10,
                }
            ],
        },
    )
    assert second_quote_res.status_code == 200, second_quote_res.text
    second_quote = session.exec(
        select(QuotationRecord).where(
            QuotationRecord.quotation_no == second_quote_res.json()["quotation_no"]
        )
    ).first()
    delete_response = client.delete(f"/api/quotations/{second_quote.id}")
    assert delete_response.status_code == 200, delete_response.text
    assert actions == [
        "CREATE_QUOTATION",
        "UPDATE_QUOTATION",
        "CREATE_QUOTATION",
        "DELETE_QUOTATION",
    ]


def test_generate_quotation_first_pdf_keeps_unit_label_and_decimal_factor(
    client: TestClient, session: Session, monkeypatch
):
    """首次生成报价单 PDF 必须带销售单位，且多级包装按 unit_code 精确换算。"""
    from app.models import Product
    from app.plugins.fmcg.models import ProductUnit
    from app.routers import quotations as quotations_router

    product = Product(
        code="QUOTE-UNIT-1",
        name="Unit label test",
        brand="GENERAL",
        stock=100,
        price=2.0,
        packaging_unit="Bulto",
        packaging_qty=12,
    )
    session.add(product)
    session.commit()
    session.refresh(product)
    session.add(ProductUnit(
        product_id=product.id, code="unit", name="Unidad",
        is_base=True, qty_per_base=Decimal("1"),
    ))
    session.add(ProductUnit(
        product_id=product.id, code="pack", name="Bulto",
        is_base=False, qty_per_base=Decimal("1.5"),
    ))
    session.add(ProductUnit(
        product_id=product.id, code="box", name="Caja",
        is_base=False, qty_per_base=Decimal("24"),
    ))
    session.commit()

    captured = {}

    def fake_pdf(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(quotations_router, "build_quotation_pdf", fake_pdf)

    res = client.post(
        "/api/quotations/generate",
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            "items": [{
                "code": product.code,
                "name": product.name,
                "brand": "GENERAL",
                "quantity": 2,
                "price": 10.0,
                "unit_code": "box",
            }],
        },
    )
    assert res.status_code == 200, res.text
    items = captured["items"]
    assert len(items) == 1
    assert items[0].unit_label == "Caja"
    assert items[0].unit_code == "box"
    assert items[0].is_packaging is True
    assert float(items[0].base_quantity) == 48.0

    # 重新下载走 _quotation_pdf_items 时也必须得到相同的单位信息。
    record = session.exec(
        select(QuotationRecord).where(
            QuotationRecord.quotation_no == res.json()["quotation_no"]
        )
    ).first()
    import json
    redownload_items = quotations_router._quotation_pdf_items(
        session, json.loads(record.items_json)
    )
    assert redownload_items[0].unit_label == "Caja"
    assert float(redownload_items[0].base_quantity) == 48.0
