"""收银管控模式（simple / strict）：极简模式放行开班与设备强绑定。"""

from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlmodel import select

from app.models import (
    CashRegisterSession,
    Client,
    ClientPaymentRecord,
    AuditLog,
    Order,
    OrderRefundRecord,
    PosDevice,
    Product,
    SystemSettings,
    _VENEZUELA_TZ,
)

INSTALL = "inst-simple-00000001"


@pytest.fixture(autouse=True)
def _stub_effective_rate(monkeypatch):
    monkeypatch.setattr(
        "app.routers.reports.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100")),
    )


def _settings_payload(mode=None, **extra):
    payload = {
        "company_name": "Tienda Simple",
        "rif": "J-12345678-9",
        "address": "Calle 1",
        "phone": "+58 400-0000000",
    }
    if mode is not None:
        payload["cash_control_mode"] = mode
    payload.update(extra)
    return payload


def _set_mode(client, mode):
    res = client.post("/api/settings", json=_settings_payload(mode))
    assert res.status_code == 200, res.text


def _seed_product(session):
    p = Product(
        code="SIMPLE-1",
        name="Producto Simple",
        brand="GENERAL",
        stock=100,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


def _seed_client(session):
    c = Client(name="Cliente Simple", credit_limit=100000, debt=0)
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def _enroll_pending_device(client):
    res = client.post(
        "/api/pos/device/enroll",
        json={
            "install_id": INSTALL,
            "hostname": "PC Simple",
            "os_name": "Windows",
            "app_version": "test",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "PENDING"
    return data["device_id"]


def _device_headers(device_id):
    return {"X-Device-Id": device_id, "X-Install-Id": INSTALL}


def _seed_yesterday_open_shift(session):
    yesterday = (datetime.now(_VENEZUELA_TZ) - timedelta(days=1)).strftime(
        "%Y-%m-%d 09:00"
    )
    shift = CashRegisterSession(
        opened_at=yesterday,
        status="OPEN",
        opened_by="test_bot",
        operator="test_bot",
        terminal_id="",
        bcv_rate_snapshot=100.0,
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift


def _order_payload(client_obj, payment_method="Cash_USD", qty=1, price="10"):
    return {
        "client_name": client_obj.name,
        "client_id": client_obj.id,
        "payment_method": payment_method,
        "sale_mode": "detal",
        "bcv_rate": 100.0,
        "items": [
            {
                "code": "SIMPLE-1",
                "name": "Producto Simple",
                "brand": "GENERAL",
                "quantity": qty,
                "price": price,
            }
        ],
    }


def test_settings_default_strict_and_rejects_invalid_mode(client, session):
    res = client.get("/api/settings")
    assert res.status_code == 200, res.text
    assert res.json()["cash_control_mode"] == "strict"

    # 非法值 400，且不能落库
    bad = client.post("/api/settings", json=_settings_payload("relaxed"))
    assert bad.status_code == 400, bad.text
    assert session.get(SystemSettings, 1).cash_control_mode == "strict"

    # 切换写入审计，记录前后值
    _set_mode(client, "simple")
    assert session.get(SystemSettings, 1).cash_control_mode == "simple"
    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "UPDATE_SETTINGS")
    ).all()
    assert any("strict -> simple" in (log.details or "") for log in logs)


def test_capabilities_exposes_cash_control_mode(client, session):
    res = client.get("/api/capabilities")
    assert res.status_code == 200, res.text
    assert res.json()["cash_control_mode"] == "strict"

    _set_mode(client, "simple")
    res = client.get("/api/capabilities")
    assert res.status_code == 200, res.text
    assert res.json()["cash_control_mode"] == "simple"
    # 读取能力不写库
    assert len(session.exec(select(SystemSettings)).all()) == 1


def test_simple_mode_with_pending_device_and_yesterday_open_shift(client, session):
    """边界组合：simple + 未绑定设备(PENDING) + 昨天遗留 OPEN 班次。

    开单、客户回款、现金退款三条链路都必须 200，新记录 shift_id 均为 None。
    """
    _seed_product(session)
    buyer = _seed_client(session)
    device_id = _enroll_pending_device(client)
    yesterday_shift = _seed_yesterday_open_shift(session)
    _set_mode(client, "simple")
    headers = _device_headers(device_id)

    # 1) 现金开单：未被重定向 403（设备未绑定），也不因旧日班次 409
    res = client.post("/api/pos/orders", json=_order_payload(buyer), headers=headers)
    assert res.status_code in (200, 201), res.text
    order_id = res.json().get("id") or res.json().get("order_id")
    order = session.get(Order, order_id)
    session.refresh(order)
    assert order.shift_id is None
    assert order.business_date == datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d")

    # 2) 客户有欠款时回款：无 OPEN 班次也能收款，payment.shift_id=None
    buyer.debt = 20.0
    session.add(buyer)
    session.commit()
    res = client.post(
        "/api/clients/repay",
        json={
            "client_id": buyer.id,
            "client_name": buyer.name,
            "amount_paid": 10.0,
            "currency": "USD",
            "payment_method": "CASH_USD",
            "bcv_rate": 100.0,
        },
        headers=headers,
    )
    assert res.status_code in (200, 201), res.text
    payment = session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == buyer.id)
    ).first()
    assert payment is not None
    assert payment.shift_id is None

    # 3) 现金退款：无 OPEN 班次也能退现，refund.shift_id=None
    res = client.post(
        f"/api/pos/orders/{order_id}/refund",
        json={"refund_method": "Cash_USD"},
        headers=headers,
    )
    assert res.status_code in (200, 201), res.text
    refund = session.exec(select(OrderRefundRecord)).first()
    assert refund is not None
    assert refund.shift_id is None

    # 旧班次没有被“借用”到任何新单据上
    assert order.shift_id != yesterday_shift.id


def test_simple_mode_attaches_todays_open_shift_when_present(client, session):
    """极简模式下当天恰好有 OPEN 班次仍会挂上，不丢班次归属。"""
    _seed_product(session)
    buyer = _seed_client(session)
    today = datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d 08:00")
    shift = CashRegisterSession(
        opened_at=today,
        status="OPEN",
        opened_by="test_bot",
        operator="test_bot",
        terminal_id="",
        bcv_rate_snapshot=100.0,
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    _set_mode(client, "simple")

    res = client.post("/api/pos/orders", json=_order_payload(buyer))
    assert res.status_code in (200, 201), res.text
    order_id = res.json().get("id") or res.json().get("order_id")
    order = session.get(Order, order_id)
    session.refresh(order)
    assert order.shift_id == shift.id


def test_daily_close_counts_shiftless_orders_and_repayments(client, session):
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    buyer = _seed_client(session)
    session.add(
        Order(
            order_no="SIMPLE-DC-1",
            client_name="C",
            operator="test_bot",
            payment_method="Cash_USD",
            bcv_rate=100.0,
            total_usd=25.0,
            total_bs=2500.0,
            base_amount_usd=25.0,
            tax_amount_usd=0.0,
            igtf_amount_usd=0.0,
            paid_at_sale_usd=25.0,
            paid_amount_usd=25.0,
            status="COMPLETED",
            payment_status="PAID",
            shift_id=None,
            created_at=now_ve,
        )
    )
    session.add(
        ClientPaymentRecord(
            client_id=buyer.id,
            client_name=buyer.name,
            amount_usd=15.0,
            bcv_rate=100.0,
            payment_method="CASH_USD",
            # ClientPaymentRecord.timestamp 是 UTC naive；当地 00:00-04:00 跑测试时
            # 直接写当地墙钟会被日结的 UTC 窗口漏掉，这里按 UTC 写入。
            timestamp=now_ve + timedelta(hours=4),
            shift_id=None,
        )
    )
    session.commit()

    date = datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d")
    res = client.get(f"/api/reports/daily-close?date={date}")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["summary"]["total_sales_usd"] == 25.0
    assert data["expected_cash_drawer"]["cashUsd"] == 40.0


def test_switching_back_to_strict_restores_guards(client, session):
    _seed_product(session)
    buyer = _seed_client(session)
    device_id = _enroll_pending_device(client)
    headers = _device_headers(device_id)

    _set_mode(client, "simple")
    ok = client.post("/api/pos/orders", json=_order_payload(buyer), headers=headers)
    assert ok.status_code in (200, 201), ok.text

    _set_mode(client, "strict")
    # 设备未绑定重新被 403 拦截
    blocked = client.post("/api/pos/orders", json=_order_payload(buyer), headers=headers)
    assert blocked.status_code == 403, blocked.text
    assert blocked.json()["detail"]["code"] == "DEVICE_NOT_BOUND"

    # 已绑定设备但没有 OPEN 班次：恢复强制开班 409
    device = session.exec(
        select(PosDevice).where(PosDevice.device_id == device_id)
    ).first()
    device.status = "BOUND"
    device.register_code = "caja1"
    session.add(device)
    session.commit()
    no_shift = client.post("/api/pos/orders", json=_order_payload(buyer), headers=headers)
    assert no_shift.status_code == 409, no_shift.text
    assert "abrir la caja" in no_shift.json()["detail"].lower()