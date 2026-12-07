import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from app.models import Product, Client, Order

def test_pos_credit_limit_exceeded(client: TestClient, session: Session):
    """测试信用额度拦截：尝试挂账超过信用额度，必须返回 400 且欠款不增加"""
    # 1. 准备数据：一个只有 5 库存、售价 $10 的商品（税费设为0，方便断言）
    part = Product(oem="TEST-POS-001", name="POS测试件", brand="GENERAL", stock=5, price=10.0, cost_price=5.0, tax_rate=0.0)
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
            {"oem": "TEST-POS-001", "name": "POS测试件", "brand": "GENERAL", "quantity": 2, "price": 10.0}
        ]
    }
    
    res = client.post("/api/pos/orders", json=payload)
    
    # 4. 断言：必须拦截成功（返回 400），且提示里包含三个金额
    # 语言无关：i18n 后默认 es，测试不应依赖文案措辞
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert "$90.00" in detail, f"缺当前欠款: {detail}"
    assert "$20.00" in detail, f"缺本次金额: {detail}"
    assert "$100.00" in detail, f"缺信用上限: {detail}"
    
    # 5. 断言：数据库里的客户欠款依然停留在 90，没被脏写
    session.expire_all()
    updated_client = session.get(Client, client_obj.id)
    assert updated_client.debt == 90.0
    
    # 6. 断言：商品库存没被扣减
    updated_part = session.exec(select(Product).where(Product.oem == "TEST-POS-001")).first()
    assert updated_part.stock == 5
    print(f"\n✅ 信用额度拦截测试通过：欠款保持 ${updated_client.debt}，库存保持 {updated_part.stock}")

def test_pos_credit_limit_exact_float_boundary(
    client: TestClient, session: Session
):
    """0.1 + 0.2 <= 0.3 必须被当作额度内，不能被 float 误判成超限。"""
    part = Product(
        oem="TEST-POS-BOUND",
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
                "oem": "TEST-POS-BOUND",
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

    # 再挂 0.01 必须拒绝，且欠款保持 0.30
    part2 = Product(
        oem="TEST-POS-BOUND-2",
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
            "oem": "TEST-POS-BOUND-2",
            "name": "额度边界件2",
            "brand": "GENERAL",
            "quantity": 1,
            "price": 0.01,
        }
    ]
    res2 = client.post("/api/pos/orders", json=payload)
    assert res2.status_code == 400, res2.text
    session.expire_all()
    assert abs(session.get(Client, client_obj.id).debt - 0.3) < 0.001


def test_pos_normal_checkout(client: TestClient, session: Session):
    """测试正常收银：现金结账，扣减库存"""
    part = Product(oem="TEST-POS-002", name="现金测试件", brand="GENERAL", stock=10, price=15.0, cost_price=10.0, tax_rate=0.0)
    session.add(part)
    session.commit()

    payload = {
        "client_name": "Cliente General",
        "bcv_rate": 40.0,
        "payment_method": "Cash_USD", # 现金
        "items": [
            {"oem": "TEST-POS-002", "name": "现金测试件", "brand": "GENERAL", "quantity": 3, "price": 15.0}
        ]
    }

    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, f"收银失败: {res.text}"

    # 验证库存扣减
    session.expire_all()
    updated_part = session.exec(select(Product).where(Product.oem == "TEST-POS-002")).first()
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
        oem="TEST-POS-FX",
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
                    "oem": part.oem,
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
        oem="TEST-CREDIT-001", name="赊销测试件", brand="GENERAL",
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
            {"oem": "TEST-CREDIT-001", "name": "赊销测试件", "brand": "GENERAL", "quantity": 2, "price": 10.0}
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
        oem="TEST-POS-IDEM",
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
                "oem": "TEST-POS-IDEM",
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


def test_pos_mayor_partial_payment_counts_against_credit_limit(
    client: TestClient, session: Session
):
    """Mayor 当场收款后只把余额挂账：收款部分必须抵扣本次欠款并突破额度拦截。"""
    part = Product(
        oem="TEST-POS-PARTIAL",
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
                "oem": "TEST-POS-PARTIAL",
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

    payload["request_id"] = "partial-with-cash"
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["paid_amount_usd"] == 10.0
    assert data["payment_status"] == "PARTIAL"

    session.expire_all()
    assert session.get(Client, client_obj.id).debt == 10.0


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
