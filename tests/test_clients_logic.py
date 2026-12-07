import pytest
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from sqlmodel import Session, select
from app.models import Client, ClientPaymentRecord, Order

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
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100.0")),
    )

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


def test_client_repay_target_order_overrides_fifo(concurrent_client, concurrent_engine, monkeypatch):
    """定向核销：指定 target_order_id 后，优先核销该订单，而非 FIFO 最早的。

    FIFO 有测试，定向分支此前无测试。还款核销错单会导致订单状态和欠款
    长期不一致。
    """
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100.0")),
    )

    with Session(concurrent_engine) as session:
        c = Client(name="TARGET", debt=100.0)
        session.add(c)
        session.commit()
        session.refresh(c)

        # OLD：50 未付，created_at 更早（FIFO 会先核销它）
        o_old = Order(
            order_no="TARGET-OLD", client_name="TARGET", client_id=c.id, operator="U",
            total_usd=50.0, total_bs=5000.0, bcv_rate=100.0, payment_method="Fiado",
            status="COMPLETED", payment_status="PARTIAL", paid_amount_usd=0.0,
            created_at=datetime(2026, 1, 1),
        )
        # NEW：50 未付，created_at 更晚，但被指定为 target
        o_new = Order(
            order_no="TARGET-NEW", client_name="TARGET", client_id=c.id, operator="U",
            total_usd=50.0, total_bs=5000.0, bcv_rate=100.0, payment_method="Fiado",
            status="COMPLETED", payment_status="PARTIAL", paid_amount_usd=0.0,
            created_at=datetime(2026, 6, 1),
        )
        session.add_all([o_old, o_new])
        session.commit()
        new_id = o_new.id
        old_id = o_old.id

    # 还款 50 USD，指定核销 NEW
    res = concurrent_client.post("/api/clients/repay", json={
        "client_name": "TARGET",
        "amount_paid": 50.0,
        "currency": "USD",
        "target_order_id": new_id,
    })
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as session:
        # NEW 被优先结清
        o_new_db = session.get(Order, new_id)
        assert o_new_db.payment_status == "PAID"
        assert abs(o_new_db.paid_amount_usd - 50.0) < 0.01

        # OLD 不受影响（仍是未付）
        o_old_db = session.get(Order, old_id)
        assert abs(o_old_db.paid_amount_usd) < 0.01
        assert o_old_db.payment_status != "PAID"

        # 客户欠款正确扣减
        c_db = session.exec(select(Client).where(Client.name == "TARGET")).first()
        assert abs(c_db.debt - 50.0) < 0.01


def test_repayment_mixed_splits_round_total_once():
    """混合支付与 POS 同口径：各渠道精确累加，最后整单只舍入一次。"""
    from app.schemas import ClientPaymentPayload, PaymentSplitItem
    from app.services.client_repayment import calculate_amount_usd_eq

    payload = ClientPaymentPayload(
        client_name="ROUND",
        splits=[
            PaymentSplitItem(method="CASH_BS", amount=1.0),
            PaymentSplitItem(method="CASH_BS", amount=1.0),
        ],
    )
    assert calculate_amount_usd_eq(payload, Decimal("3")) == Decimal("0.67")


def test_client_repay_rejects_unavailable_rate(concurrent_client, monkeypatch):
    """汇率不可用时不能按 0 记账：必须和 POS 一样拒绝。"""
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("0"), stale=True),
    )
    concurrent_client.post("/api/clients", json={"name": "RATE0"})
    res = concurrent_client.post(
        "/api/clients/repay",
        json={"client_name": "RATE0", "amount_paid": 10.0, "currency": "USD"},
    )
    assert res.status_code == 400, res.text


def test_client_repay_rejects_stale_rate(concurrent_client, monkeypatch):
    """汇率过期（>72h）时拒绝，避免按旧汇率记一笔收款。"""
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100"), stale=True),
    )
    concurrent_client.post("/api/clients", json={"name": "STALE"})
    res = concurrent_client.post(
        "/api/clients/repay",
        json={"client_name": "STALE", "amount_paid": 10.0, "currency": "BS"},
    )
    assert res.status_code == 400, res.text


def test_client_repay_prefers_client_id_over_name(concurrent_client, concurrent_engine, monkeypatch):
    """同名客户必须按 ID 核销，不能打到第一条同名记录上。"""
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100"), stale=False),
    )

    with Session(concurrent_engine) as session:
        first = Client(name="DUPLICADO", debt=10.0)
        second = Client(name="DUPLICADO", debt=10.0)
        session.add_all([first, second])
        session.commit()
        session.refresh(first)
        session.refresh(second)
        first_id = first.id
        second_id = second.id

    res = concurrent_client.post(
        "/api/clients/repay",
        json={
            "client_id": second_id,
            "client_name": "DUPLICADO",
            "amount_paid": 5.0,
            "currency": "USD",
        },
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as session:
        first_db = session.get(Client, first_id)
        second_db = session.get(Client, second_id)
        assert abs(first_db.debt - 10.0) < 0.01
        assert abs(second_db.debt - 5.0) < 0.01


def test_repayment_binds_shift_and_operator(
    concurrent_client, concurrent_engine, monkeypatch
):
    """还款必须绑当班钱箱与经手人；不再按订单原汇率记 fx_diff 虚数。

    订单成交在 rate=100，还款时 rate=120。欠款只认美元，还款日汇率仅用于把
    收到的 Bs 折成美元，不再单独记一笔「汇率差 Bs」。
    """
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("120"), stale=False),
    )

    with Session(concurrent_engine) as session:
        client_row = Client(name="FXDIFF", debt=10.0)
        session.add(client_row)
        session.commit()
        session.refresh(client_row)
        client_id = client_row.id

        # 一张 10 美元、未付清、按 rate=100 成交的挂账单
        order = Order(
            order_no="FX-0001",
            client_id=client_id,
            client_name="FXDIFF",
            operator="qa",
            payment_method="Cash_USD",
            bcv_rate=100.0,
            total_usd=10.0,
            total_bs=1000.0,
            paid_amount_usd=0.0,
            paid_at_sale_usd=0.0,
            payment_status="PENDING",
            status="COMPLETED",
        )
        session.add(order)
        session.commit()
        order_id = order.id

    res = concurrent_client.post(
        "/api/clients/repay",
        json={
            "client_id": client_id,
            "client_name": "FXDIFF",
            "amount_paid": 10.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
        },
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as session:
        record = session.exec(
            select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == client_id)
        ).one()
        assert record.shift_id is not None
        assert record.operator
        assert record.operator != ""
        assert not hasattr(record, "fx_diff_bs")

        paid_order = session.get(Order, order_id)
        assert paid_order.payment_status == "PAID"


def test_manual_rate_overrides_daily_rate_on_repayment(
    concurrent_client, concurrent_engine, monkeypatch
):
    """还款按手输汇率折美元：今日 120，手输 100 时收 1,000 Bs 正好清 $10。

    BCV 价与黑市价并存，只有经手人知道这一笔按哪个价成交；
    手输值必须压过当日行情，否则同一笔 Bs 会折错美元。
    """
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("120"), stale=False),
    )

    with Session(concurrent_engine) as session:
        client_row = Client(name="MANUALRATE", debt=10.0)
        session.add(client_row)
        session.commit()
        session.refresh(client_row)
        client_id = client_row.id

    res = concurrent_client.post(
        "/api/clients/repay",
        json={
            "client_id": client_id,
            "client_name": "MANUALRATE",
            "amount_paid": 1000.0,
            "currency": "BS",
            "payment_method": "Cash_BS",
            "bcv_rate": 100.0,
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    # 按手输 100 折算 = $10，正好清账；若按今日 120 只会抵 $8.33。
    assert abs(float(body["amount_usd_equivalent"]) - 10.0) < 0.01, body
    assert abs(float(body["remaining_debt"])) < 0.01, body

    with Session(concurrent_engine) as session:
        record = session.exec(
            select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == client_id)
        ).one()
        assert abs(float(record.bcv_rate) - 100.0) < 0.001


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
