"""审计批次4.12 修复的可证伪测试：#1/#2/#3 税控 Agent 防重打、#4 关班授权、
#5 CAS 非负、#6 导入归档守卫、#8 探测断层、#11 多终端告警。"""
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlmodel import Session, select

from app.deps import Actor
from app.fiscal.models import FiscalDocument, FiscalEvent, FiscalTerminal
from app.fiscal.service import (
    _classify_driver_error,
    issue_order_invoice,
)
from app.fiscal.drivers.base import FiscalConnectionError, FiscalDriverError
from app.models import AdminUser, AuditLog, Product, StaffUser
from app.security import hash_password
from app.services.audit import log_action


# ─────────── #1/#2：Agent 连接错误 → UNKNOWN、禁止重试/切机 ───────────
def test_agent_connection_error_is_unknown_not_retryable():
    agent_terminal = FiscalTerminal(code="AG-01", driver_key="agent")
    serial_terminal = FiscalTerminal(code="HK-01", driver_key="hka80")
    exc = FiscalConnectionError("agent sin respuesta")

    status, code, retryable = _classify_driver_error(exc, agent_terminal)
    assert (status, code, retryable) == ("UNKNOWN", "CONNECTION_UNKNOWN", False)

    status, code, retryable = _classify_driver_error(exc, serial_terminal)
    assert (status, code, retryable) == ("FAILED", "CONNECTION", True)


def test_agent_connection_error_blocks_invoice_retry(client, session, monkeypatch):
    from tests.test_fiscal_service_real import _setup

    # 4.12 起结账前必须先开班（不再自动开班）。
    r = client.post("/api/pos/shifts/open", json={"opening_float_usd": "0"})
    assert r.status_code == 200, r.text
    buyer_id = _setup(session)
    payload = {
        "client_name": "Cliente fiscal real",
        "client_id": buyer_id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "payment_splits": {"cashUsd": 30},
        "igtf_amount": 0,
        "items": [{"code": "REAL-FISCAL-1", "name": "x", "brand": "GENERAL",
                   "quantity": 3, "price": 10.0, "unit_code": "base"}],
    }
    order_id = client.post("/api/pos/orders", json=payload).json()["order_id"]

    class _BoomDriver:
        def issue_invoice(self, document):
            raise FiscalConnectionError("agent perdido")
        def close(self):
            pass
        def read_flags(self):
            return {}

    monkeypatch.setattr("app.fiscal.service.build_driver", lambda terminal: _BoomDriver())
    agent_terminal = FiscalTerminal(
        code="AG-TEST", name="t", driver_key="agent",
        connection_config=json.dumps({"port": "http://127.0.0.1:0", "agent_key": "k"}),
        enabled=True, is_default=True,
    )
    session.add(agent_terminal)
    session.commit()

    resp = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert resp.status_code == 504, resp.text  # UNKNOWN 映射为 504
    session.expire_all()
    docs = session.exec(select(FiscalDocument).where(
        FiscalDocument.order_id == order_id)).all()
    assert len(docs) == 1
    assert docs[0].status == "UNKNOWN"
    assert docs[0].retryable is False
    assert docs[0].error_code == "CONNECTION_UNKNOWN"


# ─────────── #3：failover 新建单据，主机痕迹保留 ───────────
def test_failover_creates_second_document(client, session, monkeypatch):
    from tests.test_fiscal_service_real import _setup

    # 4.12 起结账前必须先开班。
    r = client.post("/api/pos/shifts/open", json={"opening_float_usd": "0"})
    assert r.status_code == 200, r.text
    buyer_id = _setup(session)
    payload = {
        "client_name": "Cliente fiscal real",
        "client_id": buyer_id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "payment_splits": {"cashUsd": 30},
        "igtf_amount": 0,
        "items": [{"code": "REAL-FISCAL-1", "name": "x", "brand": "GENERAL",
                   "quantity": 3, "price": 10.0, "unit_code": "base"}],
    }
    order_id = client.post("/api/pos/orders", json=payload).json()["order_id"]

    primary = FiscalTerminal(code="HK-P", name="t", driver_key="hka80",
                             connection_config=json.dumps({"port": "x"}),
                             enabled=True, is_default=True)
    standby = FiscalTerminal(code="HK-S", name="t", driver_key="hka80",
                             connection_config=json.dumps({"port": "x"}),
                             enabled=True, is_default=False)
    session.add(primary)
    session.add(standby)
    session.commit()
    session.refresh(primary)
    session.refresh(standby)

    calls = {"n": 0}

    class _Flaky:
        def issue_invoice(self, document):
            calls["n"] += 1
            if calls["n"] == 1:
                raise FiscalConnectionError("puerto caído")
            return SimpleNamespace(
                success=True, invoice_no="00031888", control_no=None,
                fiscal_serial="Z7C7022986",
                issued_at=__import__("datetime").datetime(2026, 12, 1, 10, 0),
                is_training=False, capability_warnings=[], total_bs=20000.0,
            )
        def close(self):
            pass
        def read_flags(self):
            return {}

    flaky = _Flaky()
    monkeypatch.setattr("app.fiscal.service.build_driver", lambda terminal: flaky)
    monkeypatch.setattr(
        "app.fiscal.service.standby_terminal_for",
        lambda session, workstation_id, exclude_id=None: standby,
    )
    from app.fiscal.service import issue_order_invoice as svc_issue
    from app.models import Order

    order = session.get(Order, order_id)
    doc = svc_issue(session, order, actor="qa", actor_role="admin", terminal_id=primary.id)
    session.expire_all()
    docs = session.exec(select(FiscalDocument).where(
        FiscalDocument.order_id == order_id).order_by(FiscalDocument.id)).all()
    assert len(docs) == 2, [d.status for d in docs]
    by_terminal = {d.terminal_id: d for d in docs}
    assert by_terminal[primary.id].status == "FAILED"
    assert by_terminal[standby.id].status == "ISSUED"
    events = session.exec(select(FiscalEvent).where(
        FiscalEvent.event_type == "FISCAL_FAILOVER")).all()
    assert len(events) == 1


# ─────────── #4：关班差异必须真实授权 ───────────
def test_close_authorization_gate_unit(session, monkeypatch):
    from app.routers import pos_shifts as pos_router

    fake_shift = SimpleNamespace()
    monkeypatch.setattr(
        pos_router.shifts,
        "build_shift_summary",
        lambda session, shift, end_ve=None: {
            "expected_cash_drawer": {"cashUsd": 10.0},
            "bcv_rate": 100.0,
        },
    )
    cashier = Actor(username="cajero", role="cashier", permissions=["pos:checkout"])
    with pytest.raises(Exception) as exc:
        pos_router._verify_close_authorization(
            session, cashier, fake_shift, {"cashUsd": 5.0},
            auth_mode="password", authorization="",
        )
    assert exc.value.status_code == 403

    manager = Actor(username="manager", role="manager", permissions=["shift:manage"])
    name = pos_router._verify_close_authorization(
        session, manager, fake_shift, {"cashUsd": 5.0}, "", ""
    )
    assert name == "manager"

    # 无差异时不拦，授权名保持空
    name = pos_router._verify_close_authorization(
        session, cashier, fake_shift, {"cashUsd": 10.0}, "", ""
    )
    assert name == ""


def test_close_without_difference_still_works(client, session):
    r = client.post("/api/pos/shifts/open", json={"opening_float_usd": "10"})
    assert r.status_code == 200, r.text
    r = client.post("/api/pos/shifts/current/close", json={
        "actual_cash_usd": "10", "actual_cash_bs": "0", "actual_card_pos_bs": "0",
        "actual_pago_movil_bs": "0", "actual_transfer_bs": "0",
        "actual_zelle_usd": "0", "actual_usdt_usd": "0", "actual_biopago_bs": "0",
    })
    assert r.status_code == 200, r.text


# ─────────── #5：CAS 拒绝负库存 ───────────
def test_part_update_rejects_negative_stock(client, session):
    p = Product(code="NEG-1", name="x", brand="GENERAL", stock=3,
                price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(p)
    session.commit()
    session.refresh(p)
    r = client.put(f"/api/parts/{p.id}/json", json={
        "code": "NEG-1", "name": "x", "brand": "GENERAL", "category": "T",
        "stock": -1, "expected_stock": 3, "price": "10", "tax_rate": "0",
    })
    assert r.status_code == 422
    session.expire_all()
    assert session.get(Product, p.id).stock == 3


# ─────────── #6：导入 Activo=No 不能归档有库存商品 ───────────
def test_import_cannot_archive_stocked_part(client, session):
    p = Product(code="ARC-1", name="x", brand="GENERAL", stock=5,
                price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(p)
    session.commit()
    csv_data = "Código,Nombre,Marca,Categoría,Activo\nARC-1,Parte,GENERAL,T,No\n"
    r = client.post("/api/import/parts",
                    files={"file": ("parts.csv", csv_data.encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["has_errors"] is True
    assert any("desactivar" in e for e in body["errors"])
    session.expire_all()
    assert session.get(Product, p.id).is_active is True


# ─────────── #8：探测先记断层再同步 ───────────
def test_probe_records_sequence_gap_before_sync(client, session, monkeypatch):
    terminal = FiscalTerminal(code="HK-PROBE", name="t", driver_key="hka80",
                              connection_config=json.dumps({"port": "x"}),
                              enabled=True, is_default=True,
                              last_invoice_no="00000005")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)

    class _ProbeDriver:
        def probe(self):
            return SimpleNamespace(ready=True, mode="training", fiscal_mode=False,
                                   flags={}, last_invoice_no="00000009", rif="J-1",
                                   machine_registration="m", error_code=None,
                                   error_message=None)
        def close(self):
            pass

    # 终端探测已拆到 fiscal_terminals 子路由，补丁要打在真正调用它的模块上。
    monkeypatch.setattr("app.routers.fiscal_terminals.build_driver", lambda t: _ProbeDriver())
    r = client.post(f"/api/fiscal/terminals/{terminal.id}/probe", json={})
    assert r.status_code == 200, r.text
    events = session.exec(select(FiscalEvent).where(
        FiscalEvent.event_type == "FISCAL_SEQUENCE_GAP",
        FiscalEvent.terminal_id == terminal.id,
    )).all()
    assert len(events) == 1
    assert "expected" in events[0].payload


# ─────────── #11：多终端开班告警 ───────────
def test_multi_terminal_warning_logged(client, session):
    # 同一操作员同一时刻只能有一个 OPEN 抽屉（跨终端也会 409），
    # 所以按「开班→关班→下一台」顺序在 3 个终端开班触发告警。
    for i in range(3):
        r = client.post(
            "/api/pos/shifts/open",
            json={"opening_float_usd": "1"},
            headers={"X-Terminal-Id": f"TERM-{i}"},
        )
        assert r.status_code == 200, r.text
        r = client.post("/api/pos/shifts/current/close", json={
            "actual_cash_usd": "1", "actual_cash_bs": "0",
            "actual_card_pos_bs": "0", "actual_pago_movil_bs": "0",
            "actual_transfer_bs": "0", "actual_zelle_usd": "0",
            "actual_usdt_usd": "0", "actual_biopago_bs": "0",
        })
        assert r.status_code == 200, r.text
    warnings = session.exec(select(AuditLog).where(
        AuditLog.action == "SHIFT_MULTI_TERMINAL_WARNING")).all()
    assert len(warnings) >= 1
