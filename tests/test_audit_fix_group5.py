"""审计修复组5的可证伪测试：P1–P4 / T1–T3 / W6 / 发票号查重 / 3% IGTF 恒等式 / token 吊销。"""
import json
from datetime import datetime
from decimal import Decimal

import pytest
from sqlmodel import Session, select

from app.deps import has_permission_set
from app.fiscal.models import FiscalEvent, FiscalTerminal
from app.fiscal.service import _next_mock_sequence, _record_sequence_gap
from app.models import (
    CashRegisterSession,
    Client,
    Order,
    OrderItem,
    Product,
    StaffUser,
)
from app.security import hash_password


def _staff(session, username, perms, role="staff"):
    staff = StaffUser(
        username=username,
        password_hash=hash_password("StaffPass123"),
        role=role,
        permissions_json=json.dumps(perms),
    )
    session.add(staff)
    session.commit()
    session.refresh(staff)
    return staff


def _login(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "StaffPass123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _mk_part(session, code, stock=100, price=10.0, cost=5.0, tax=0.0):
    p = Product(code=code, name=code, brand="GENERAL", stock=stock,
                price=price, cost_price=cost, tax_rate=tax)
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


HANDOVER = {
    "bcv_rate": "100",
    "system_base_amount_usd": "10",
    "system_tax_amount_usd": "0",
    "system_igtf_amount_usd": "0",
    "system_card_pos_bs": "0",
    "system_pago_movil_bs": "0",
    "system_cash_bs": "0",
    "system_cash_usd": "10",
    "system_zelle_usd": "0",
    "system_transfer_bs": "0",
    "system_usdt_usd": "0",
    "actual_card_pos_bs": "0",
    "actual_pago_movil_bs": "0",
    "actual_cash_bs": "0",
    "actual_cash_usd": "10",
    "actual_zelle_usd": "0",
    "actual_transfer_bs": "0",
    "actual_usdt_usd": "0",
    "system_total_usd": "10",
}


# ─────────── P1：shift:report 不能伪造关账台账 ───────────
def test_p1_shift_report_cannot_write_handover(real_auth_client, session):
    _staff(session, "p1_viewer", ["shift:report"])
    headers = _login(real_auth_client, "p1_viewer")
    before = len(session.exec(select(CashRegisterSession)).all())
    r = real_auth_client.post("/api/pos/shift-handover", json=HANDOVER, headers=headers)
    assert r.status_code == 403
    assert len(session.exec(select(CashRegisterSession)).all()) == before


# ─────────── P2：报表角色看日结不得自动开箱 ───────────
def test_p2_report_viewer_does_not_create_drawer(real_auth_client, session):
    _staff(session, "p2_viewer", ["shift:report"])
    headers = _login(real_auth_client, "p2_viewer")
    before = len(session.exec(select(CashRegisterSession)).all())
    r = real_auth_client.get("/api/pos/cash-close", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["shift"] is None
    assert len(session.exec(select(CashRegisterSession)).all()) == before


# ─────────── P3：普通收银员带 client_id 只能看自己的单 ───────────
def test_p3_client_id_respects_operator_scope(real_auth_client, session):
    _staff(session, "p3_cashier", ["pos:access"])
    c = Client(name="P3 CLIENTE", debt=0)
    session.add(c)
    session.commit()
    session.refresh(c)
    for no, op in (("P3-OWN", "p3_cashier"), ("P3-OTHER", "otro_cajero")):
        session.add(Order(
            order_no=no, client_name=c.name, client_id=c.id, operator=op,
            payment_method="Cash_USD", bcv_rate=100.0, total_usd=10.0,
            total_bs=1000.0, payment_status="PAID", paid_amount_usd=10.0,
            paid_at_sale_usd=10.0, status="COMPLETED",
            created_at=datetime(2026, 12, 1),
        ))
    session.commit()
    headers = _login(real_auth_client, "p3_cashier")
    r = real_auth_client.get(
        f"/api/pos/orders/paginated?client_id={c.id}", headers=headers
    )
    assert r.status_code == 200, r.text
    body = r.json()
    operators = {item["operator"] for item in body["items"]}
    assert operators == {"p3_cashier"}, body


# ─────────── P4：员工通配符失效 + 发 "*" 被拒 ───────────
def test_p4_staff_wildcard_no_longer_omnipotent():
    assert has_permission_set("staff", ["*"], "pos:checkout") is False
    assert has_permission_set("cashier", ["*"], "parts:manage") is False
    assert has_permission_set("manager", ["*"], "pos:checkout") is True


def test_p4_admin_cannot_grant_wildcard(client, session):
    r = client.post("/api/staff", json={
        "username": "p4_star", "password": "X12345678", "role": "cashier",
        "permissions": ["*"],
    })
    assert r.status_code == 400


# ─────────── T1：部分退款后补开正单，单据头 == 机器净额 ───────────
def test_t1_real_invoice_totals_net_of_refunds(client, session, monkeypatch):
    from tests.test_fiscal_service_real import _FakeDriver, _register_hka, _setup

    buyer_id = _setup(session)
    payload = {
        "client_name": "Cliente fiscal real",
        "client_id": buyer_id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 30},
        "igtf_amount": 0,
        "items": [
            {
                "code": "REAL-FISCAL-1",
                "name": "Harina de maíz 1kg",
                "brand": "GENERAL",
                "quantity": 3,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }
    order_id = client.post("/api/pos/orders", json=payload).json()["order_id"]
    # 部分退款一件（整单退会变成 REFUNDED，不可开票——那是正确行为）
    oi = session.exec(select(OrderItem).where(OrderItem.order_id == order_id)).first()
    r = client.post(f"/api/pos/orders/{order_id}/refund", json={
        "items": [{"order_item_id": oi.id, "quantity": 1}],
    })
    assert r.status_code == 200, r.text

    driver = _FakeDriver()
    monkeypatch.setattr("app.fiscal.service.build_driver", lambda terminal: driver)
    _register_hka(client)
    issued = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert issued.status_code == 200, issued.text
    doc = issued.json()["document"]
    # 单据头必须等于 行合计 base+tax+igtf（退后净额），而不是退前 gross。
    line_sum = doc["base_total_bs"] + doc["tax_total_bs"] + doc["igtf_total_bs"]
    assert abs(doc["total_bs"] - line_sum) < 0.02, doc
    order = session.get(Order, order_id)
    assert abs(doc["total_bs"] - (order.total_usd - r.json()["refund_amount_usd"]) * order.bcv_rate) < 0.02, doc


# ─────────── T2：号段断层产生告警事件 ───────────
def test_t2_sequence_gap_writes_event(session):
    terminal = FiscalTerminal(code="GAP-01", name="t", driver_key="mock")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    _record_sequence_gap(session, terminal, "00000005", "00000009", "qa", order_id=None)
    session.commit()
    events = session.exec(select(FiscalEvent).where(
        FiscalEvent.event_type == "FISCAL_SEQUENCE_GAP")).all()
    assert len(events) == 1
    assert "expected" in events[0].payload


def test_t2_no_gap_event_on_sequence(session):
    terminal = FiscalTerminal(code="GAP-02", name="t", driver_key="mock")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    _record_sequence_gap(session, terminal, "00000005", "00000006", "qa")
    session.commit()
    assert not session.exec(select(FiscalEvent).where(
        FiscalEvent.event_type == "FISCAL_SEQUENCE_GAP")).all()


# ─────────── T3：mock 序号推导失败时回退到已有最大号 ───────────
def test_t3_mock_sequence_falls_back_to_existing_max(session):
    from app.fiscal.models import FiscalDocument
    terminal = FiscalTerminal(code="MOCK-01", name="t", driver_key="mock",
                              last_invoice_no="BROKEN")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    session.add(FiscalDocument(
        terminal_id=terminal.id, document_type="INVOICE", status="ISSUED",
        idempotency_key="mock:prev:1", fiscal_invoice_no="MOCK-00000042",
    ))
    session.commit()
    session.refresh(terminal)
    assert _next_mock_sequence(session, terminal) == 43


# ─────────── W6：退款弹窗 IGTF 分摊按 base+tax ───────────
def test_w6_refundable_amounts_match_backend_formula(client, session):
    _mk_part(session, "W6-TAXED", stock=100, price=10.0, cost=5.0, tax=0.16)
    _mk_part(session, "W6-EXEMPT", stock=100, price=10.0, cost=5.0, tax=0.0)
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [
            {"code": "W6-TAXED", "name": "x", "brand": "GENERAL", "quantity": 2, "price": "10"},
            {"code": "W6-EXEMPT", "name": "x", "brand": "GENERAL", "quantity": 3, "price": "10"},
        ],
    })
    assert r.status_code == 200, r.text
    oid = r.json()["order_id"]
    session.expire_all()
    order = session.get(Order, oid)
    # 手工给这张单塞 IGTF 3（模拟税控单），验证分摊公式一致性
    order.igtf_amount_usd = 3.0
    session.add(order)
    session.commit()

    res = client.get("/api/pos/orders")
    assert res.status_code == 200
    matches = [i for i in res.json() if i["dbId"] == oid]
    assert len(matches) == 1
    refundable = matches[0]["items"]
    taxed = next(i for i in refundable if i["code"] == "W6-TAXED")
    exempt = next(i for i in refundable if i["code"] == "W6-EXEMPT")
    # taxed goods = 20, exempt goods = 30 → igtf 3 按 20/50 与 30/50 分
    assert abs(taxed["refundable_amount_usd"] - (20.0 + 3.0 * 20 / 50)) < 0.02, taxed
    assert abs(exempt["refundable_amount_usd"] - (30.0 + 3.0 * 30 / 50)) < 0.02, exempt


# ─────────── 批次6：手工回填发票号查重 ───────────
def test_manual_resolve_duplicate_invoice_no_409(client, session):
    _mk_part(session, "DUP-1", stock=50, tax=0.0)
    c = Client(name="DUP CLIENTE", debt=0, credit_limit=1000, rif_or_cedula="J-12345678-9")
    session.add(c)
    session.commit()
    session.refresh(c)
    ids = []
    for i in range(2):
        r = client.post("/api/pos/orders", json={
            "client_name": c.name, "client_id": c.id,
            "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_USD",
            "payment_splits": {"cashUsd": 10, "cardPos": 0, "pagoMovil": 0, "cashBs": 0},
            "igtf_amount": "0",
            "items": [{"code": "DUP-1", "name": "x", "brand": "GENERAL",
                       "quantity": 1, "price": "10"}],
        })
        assert r.status_code == 200, r.text
        ids.append(r.json()["order_id"])
    docs = []
    for oid in ids:
        r = client.post(f"/api/fiscal/orders/{oid}/invoice", json={"outcome": "timeout"})
        assert r.status_code == 504, r.text
        docs.append(r.json()["detail"]["document"]["id"])
    body = {"invoice_no": "00000099", "control_no": "CTRL-99", "reason": "audit"}
    r1 = client.post(f"/api/fiscal/documents/{docs[0]}/manual", json=body)
    r2 = client.post(f"/api/fiscal/documents/{docs[1]}/manual", json=body)
    assert r1.status_code == 200, r1.text
    assert r2.status_code == 409
    assert "FISCAL_DUPLICATE_INVOICE_NO" in r2.text


# ─────────── 批次6：3% IGTF 下资金恒等式 ───────────
@pytest.fixture
def igtf_on(monkeypatch):
    import app.config as cfg
    monkeypatch.setattr(cfg, "IGTF_RATE", 0.03)


def test_igtf_3pct_order_identity(client, session, igtf_on):
    _mk_part(session, "IGTF-IDENT", stock=100, price=10.0, cost=5.0, tax=0.16)
    c = Client(name="IGTF IDENT", debt=0, credit_limit=1000, rif_or_cedula="V-12345678-9")
    session.add(c)
    session.commit()
    session.refresh(c)
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_USD",
        "payment_splits": {"cashUsd": 11.9, "cardPos": 0, "pagoMovil": 0, "cashBs": 0},
        "igtf_amount": "0.3",
        "items": [{"code": "IGTF-IDENT", "name": "x", "brand": "GENERAL",
                   "quantity": 1, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    body = r.json()
    # 恒等式：total == base + tax + igtf；实收 == total（无找零）
    assert abs(body["total_usd"] - (body["base_amount_usd"] + body["tax_amount_usd"] + body["igtf_amount_usd"])) < 0.001
    assert abs(body["paid_amount_usd"] - body["total_usd"]) < 0.001
    assert body["payment_status"] == "PAID"


# ─────────── 批次6：token_version 吊销旧 token ───────────
def test_token_version_bump_revokes_old_token(real_auth_client, session):
    staff = _staff(session, "tv_staff", ["pos:access"])
    headers = _login(real_auth_client, "tv_staff")
    staff.token_version = 2
    session.add(staff)
    session.commit()
    r = real_auth_client.get("/api/pos/orders", headers=headers)
    assert r.status_code == 401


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
