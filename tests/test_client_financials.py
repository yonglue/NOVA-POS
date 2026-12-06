import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from app.models import Client, ClientPaymentRecord

def test_client_partial_repayment(client: TestClient, session: Session):
    """测试正常部分还款：欠款 $100，还 $40，剩 $60"""
    # 1. 准备客户
    client_obj = Client(name="正常还款客户", debt=100.0, credit_limit=500.0)
    session.add(client_obj)
    session.commit()

    # 2. 发起还款请求
    payload = {
        "client_name": "正常还款客户",
        "amount_paid": 40.0,
        "currency": "USD",
        "payment_method": "Cash_USD"
    }
    res = client.post("/api/clients/repay", json=payload)
    assert res.status_code == 200, f"还款失败: {res.text}"

    # 3. 断言欠款变为 60
    session.expire_all()
    updated_client = session.get(Client, client_obj.id)
    assert updated_client.debt == 60.0

    # 4. 断言生成了一条还款流水记录
    payment = session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_name == "正常还款客户")).first()
    assert payment is not None
    assert payment.amount_usd == 40.0
    print(f"\n✅ 正常还款测试通过：欠款从 $100 降至 ${updated_client.debt}")


def test_client_repayment_request_id_is_separate_from_business_reference(
    client: TestClient, session: Session
):
    client_obj = Client(name="幂等参考号客户", debt=100.0, credit_limit=500.0)
    session.add(client_obj)
    session.commit()

    payload = {
        "client_name": client_obj.name,
        "amount_paid": 40.0,
        "currency": "USD",
        "payment_method": "Cash_USD",
        "reference_no": "BANK-REF-001",
    }
    headers = {"X-Request-Id": "repayment-request-001"}
    first = client.post("/api/clients/repay", json=payload, headers=headers)
    retry = client.post("/api/clients/repay", json=payload, headers=headers)

    assert first.status_code == 200
    assert retry.status_code == 200
    assert retry.json()["idempotent"] is True

    session.expire_all()
    updated_client = session.get(Client, client_obj.id)
    payments = session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == client_obj.id)
    ).all()
    assert updated_client.debt == 60.0
    assert len(payments) == 1
    assert payments[0].reference_no == "BANK-REF-001"


def test_client_repayment_body_request_id_replays_and_rejects_changed_amount(
    client: TestClient, session: Session
):
    client_obj = Client(name="Body 幂等客户", debt=100.0, credit_limit=500.0)
    session.add(client_obj)
    session.commit()

    payload = {
        "client_name": client_obj.name,
        "amount_paid": 40.0,
        "currency": "USD",
        "payment_method": "Cash_USD",
        "request_id": "repay-body-001",
    }
    first = client.post("/api/clients/repay", json=payload)
    retry = client.post("/api/clients/repay", json=payload)
    changed = client.post(
        "/api/clients/repay",
        json={**payload, "amount_paid": 20.0},
    )

    assert first.status_code == 200
    assert retry.status_code == 200
    assert retry.json()["idempotent"] is True
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"

    session.expire_all()
    assert session.get(Client, client_obj.id).debt == 60.0
    payments = session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == client_obj.id)
    ).all()
    assert len(payments) == 1


def test_client_overpayment_bug(client: TestClient, session: Session):
    """测试超额还款拦截（目前后端存在漏洞，此测试预期会失败）"""
    # 1. 准备客户：只欠 $10
    client_obj = Client(name="超额还款客户", debt=10.0, credit_limit=500.0)
    session.add(client_obj)
    session.commit()

    # 2. 尝试还款 $50
    payload = {
        "client_name": "超额还款客户",
        "amount_paid": 50.0,
        "currency": "USD",
        "payment_method": "Cash_USD"
    }
    res = client.post("/api/clients/repay", json=payload)
    
    # 3. 期望后端应该拦截并报错 (由于现在没写拦截，这里会 AssertionError 失败)
    session.expire_all()
    updated_client = session.get(Client, client_obj.id)
    
    assert res.status_code == 400, f"❌ 发现漏洞：系统允许超额还款，客户欠款变成了 ${updated_client.debt}"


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
