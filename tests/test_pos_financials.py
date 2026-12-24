import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from app.models import Product, Client, Order
from app.services.config_service import get_system_settings


def _set_credit_control(session: Session, enabled: bool) -> None:
    settings = get_system_settings(session)
    settings.client_credit_control_enabled = enabled
    session.add(settings)
    session.commit()


def test_pos_credit_limit_enforced_and_bypassed_when_switch_off(client: TestClient, session: Session):
    """总开关开启时超信用额度拦截（400）；关闭后可继续挂账且欠款/库存如实记录。"""
    # 1. 准备数据：一个只有 5 库存、售价 $10 的商品（税费设为0，方便断言）
    part = Product(code="TEST-POS-001", name="POS测试件", brand="GENERAL", stock=5, price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(part)
    
    # 2. 准备客户：当前欠款 $90，信用上限 $100（还能挂 10 块，但我们要买 20 块）
    client_obj = Client(name="额度测试客户", debt=90.0, credit_limit=100.0)
    session.add(client_obj)
    session.commit()

    # 3. 发起 POST 请求：买 2 个，总价 $20，支付方式为挂账 (Fiado)
    payload = {
        "client_id": client_obj.id,
        "client_name": client_obj.name,
        "bcv_rate": 40.0, 
        "payment_method": "Fiado_USD", # 挂账
        "sale_mode": "mayor",
        "items": [
            {"code": "TEST-POS-001", "name": "POS测试件", "brand": "GENERAL", "quantity": 2, "price": 10.0}
        ]
    }
    
    # 默认总开关开启：拦截超额度挂账
    blocked = client.post("/api/pos/orders", json=payload)
    assert blocked.status_code == 400, blocked.text

    # 关闭总开关：允许超额度挂账，欠款和库存如实落账
    _set_credit_control(session, False)
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    assert res.json()["client_debt_after"] == 110.0

    session.expire_all()
    updated_client = session.get(Client, client_obj.id)
    assert updated_client.debt == 110.0

    updated_part = session.exec(select(Product).where(Product.code == "TEST-POS-001")).first()
    assert updated_part.stock == 3

def test_pos_credit_limit_boundary_enforced_and_bypassed_when_switch_off(
    client: TestClient, session: Session
):
    """总开关开启时 0.1+0.2 恰好放行、再超 0.01 拦截；关闭后超 0.01 仍可挂账。"""
    part = Product(
        code="TEST-POS-BOUND",
        name="额度边界件",
        brand="GENERAL",
        stock=10,
        price=0.2,
        cost_price=0.1,
        tax_rate=0.0,
    )
    session.add(part)
    client_obj = Client(name="额度边界客户", debt=0.1, credit_limit=0.3)
    session.add(client_obj)
    session.commit()

    payload = {
        "client_id": client_obj.id,
        "client_name": client_obj.name,
        "payment_method": "Pago_Mixto",
        "sale_mode": "mayor",
        "payment_splits": {
            "cashUsd": 0,
            "cardPos": 0,
            "pagoMovil": 0,
            "cashBs": 0,
        },
        "items": [
            {
                "code": "TEST-POS-BOUND",
                "name": "额度边界件",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 0.2,
            }
        ],
    }
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text

    session.expire_all()
    updated = session.get(Client, client_obj.id)
    assert abs(updated.debt - 0.3) < 0.001, f"debt={updated.debt}"

    # 再挂 0.01：总开关开启时拦截（400）；关闭后成功且欠款变为 0.31。
    part2 = Product(
        code="TEST-POS-BOUND-2",
        name="额度边界件2",
        brand="GENERAL",
        stock=10,
        price=0.01,
        cost_price=0.0,
        tax_rate=0.0,
    )
    session.add(part2)
    session.commit()
    payload["items"] = [
        {
            "code": "TEST-POS-BOUND-2",
            "name": "额度边界件2",
            "brand": "GENERAL",
            "quantity": 1,
            "price": 0.01,
        }
    ]
    blocked = client.post("/api/pos/orders", json=payload)
    assert blocked.status_code == 400, blocked.text

    _set_credit_control(session, False)
    res2 = client.post("/api/pos/orders", json=payload)
    assert res2.status_code == 200, res2.text
    session.expire_all()
    assert abs(session.get(Client, client_obj.id).debt - 0.31) < 0.001


def test_pos_normal_checkout(client: TestClient, session: Session):
    """测试正常收银：现金结账，扣减库存"""
    part = Product(code="TEST-POS-002", name="现金测试件", brand="GENERAL", stock=10, price=15.0, cost_price=10.0, tax_rate=0.0)
    session.add(part)
    session.commit()

    payload = {
        "client_name": "Cliente General",
        "bcv_rate": 40.0,
        "payment_method": "Cash_USD", # 现金
        "items": [
            {"code": "TEST-POS-002", "name": "现金测试件", "brand": "GENERAL", "quantity": 3, "price": 15.0}
        ]
    }

    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, f"收银失败: {res.text}"

    # 验证库存扣减
    session.expire_all()
    updated_part = session.exec(select(Product).where(Product.code == "TEST-POS-002")).first()
    assert updated_part.stock == 7 # 10 - 3 = 7
    print(f"\n✅ 正常收银测试通过：库存成功扣减至 {updated_part.stock}")


def test_pos_checkout_uses_authoritative_rate_not_payload(
    client: TestClient, session: Session, monkeypatch
):
    from decimal import Decimal
    from types import SimpleNamespace

    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("37.1250")),
    )
    part = Product(
        code="TEST-POS-FX",
        name="汇率测试件",
        brand="GENERAL",
        stock=5,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()

    response = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            "bcv_rate": 999999.0,
            "items": [
                {
                    "code": part.code,
                    "name": part.name,
                    "brand": part.brand,
                    "quantity": 2,
                    "price": 10.0,
                }
            ],
        },
    )

    assert response.status_code == 200, response.text
    session.expire_all()
    order = session.exec(select(Order).order_by(Order.id.desc())).first()
    assert order.bcv_rate == 37.125
    assert order.total_bs == 742.5


def test_pos_partial_credit_returns_due_date_and_debt_after(client: TestClient, session: Session):
    """赊销（付一部分）响应必须带到期日/账期/挂账后累计欠款，小票与前端依赖这些字段。"""
    from datetime import datetime, timedelta

    part = Product(
        code="TEST-CREDIT-001", name="赊销测试件", brand="GENERAL",
        stock=10, price=10.0, cost_price=5.0, tax_rate=0.0,
    )
    client_obj = Client(name="赊销测试客户", debt=0.0, credit_limit=1000.0, payment_terms=60)
    session.add(part)
    session.add(client_obj)
    session.commit()

    payload = {
        "client_id": client_obj.id,
        "client_name": client_obj.name,
        "payment_method": "Pago_Mixto",
        "sale_mode": "mayor",
        "payment_splits": {"cashUsd": 8.0},
        "items": [
            {"code": "TEST-CREDIT-001", "name": "赊销测试件", "brand": "GENERAL", "quantity": 2, "price": 10.0}
        ],
    }
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["payment_status"] == "PARTIAL"
    assert data["payment_terms"] == 60
    assert data["due_date"] is not None
    due = datetime.strptime(data["due_date"], "%Y-%m-%d").date()
    expected = (datetime.now() + timedelta(days=60)).date()
    assert abs((due - expected).days) <= 1, f"{due} vs {expected}"
    # 赊 12 美元，累计欠款应为 12
    assert round(data["client_debt_after"], 2) == 12.0

    session.expire_all()
    updated = session.get(Client, client_obj.id)
    assert round(updated.debt, 2) == 12.0


def test_pos_request_id_replays_same_cart_and_rejects_changed_cart(
    client: TestClient, session: Session
):
    part = Product(
        code="TEST-POS-IDEM",
        name="幂等测试件",
        brand="GENERAL",
        stock=10,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()

    payload = {
        "client_name": "Cliente General",
        "bcv_rate": 40.0,
        "payment_method": "Cash_USD",
        "sale_mode": "mayor",
        "request_id": "pos-order-idem-001",
        "items": [
            {
                "code": "TEST-POS-IDEM",
                "name": "幂等测试件",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
    }
    first = client.post("/api/pos/orders", json=payload)
    retry = client.post("/api/pos/orders", json=payload)
    changed = client.post(
        "/api/pos/orders",
        json={
            **payload,
            "items": [{**payload["items"][0], "quantity": 2}],
        },
    )

    assert first.status_code == 200, first.text
    assert retry.status_code == 200, retry.text
    assert retry.json()["idempotent"] is True
    assert changed.status_code == 409, changed.text
    assert changed.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"

    session.expire_all()
    orders = session.exec(
        select(Order).where(Order.request_id == "pos-order-idem-001")
    ).all()
    assert len(orders) == 1
    assert session.get(Product, part.id).stock == 9


def test_pos_mayor_partial_payment_respects_credit_control_switch(
    client: TestClient, session: Session
):
    """总开关开启时超额度全挂拦截；关闭后当场部分收款仍按实收拆分，余额挂账如实累计。"""
    part = Product(
        code="TEST-POS-PARTIAL",
        name="部分收款件",
        brand="GENERAL",
        stock=5,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(part)
    client_obj = Client(
        name="部分收款客户",
        debt=0.0,
        credit_limit=15.0,
        payment_terms=30,
    )
    session.add(client_obj)
    session.commit()

    payload = {
        "client_id": client_obj.id,
        "client_name": client_obj.name,
        "payment_method": "Pago_Mixto",
        "sale_mode": "mayor",
        "bcv_rate": 40.0,
        "payment_splits": {"cashUsd": 10.0, "cashBs": 0, "pagoMovil": 0, "cardPos": 0},
        "items": [
            {
                "code": "TEST-POS-PARTIAL",
                "name": "部分收款件",
                "brand": "GENERAL",
                "quantity": 2,
                "price": 10.0,
            }
        ],
    }

    full_credit = dict(payload)
    full_credit["payment_splits"] = {"cashUsd": 0, "cashBs": 0, "pagoMovil": 0, "cardPos": 0}
    full_credit["request_id"] = "partial-credit-only"
    blocked = client.post("/api/pos/orders", json=full_credit)
    assert blocked.status_code == 400, blocked.text

    _set_credit_control(session, False)
    full_credit_res = client.post("/api/pos/orders", json=full_credit)
    assert full_credit_res.status_code == 200, full_credit_res.text
    assert full_credit_res.json()["payment_status"] == "UNPAID"

    payload["request_id"] = "partial-with-cash"
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["paid_amount_usd"] == 10.0
    assert data["payment_status"] == "PARTIAL"

    session.expire_all()
    assert session.get(Client, client_obj.id).debt == 30.0


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
