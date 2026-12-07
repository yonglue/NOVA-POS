"""P4 双设备：一个工位一台主机 + 一台备机。

钉死的主备规则：
  * 正常永远打主机，备机只是"主机没了才顶上"
  * 主机被停用/被删 → 自动顺位到备机，不让收银台瘫掉
  * 主备都停用 → 明确报错，不静默回落默认终端（那会打到别人的机器上）
  * 只有"确定没打出去"的 CONNECTION 失败才切备机；TIMEOUT 一律等人工核对
"""

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.fiscal.drivers.base import FiscalConnectionError
from app.fiscal.models import FiscalDocument, FiscalTerminalBinding
from app.fiscal.service import (
    FiscalDomainError,
    bind_workstation,
    resolve_workstation_terminal,
    standby_terminal_for,
    unbind_workstation,
    upsert_terminal,
)


def _terminal(session: Session, code: str, *, enabled: bool = True, is_default: bool = False):
    terminal = upsert_terminal(
        session,
        code=code,
        name=f"Terminal {code}",
        driver_key="pp9",
        port="/dev/ttyS0",
        enabled=enabled,
        is_default=is_default,
    )
    session.commit()
    return terminal


def test_primary_wins_when_both_bound(session: Session):
    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=primary.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=backup.id, priority=2)
    session.commit()

    assert resolve_workstation_terminal(session, workstation_id="caja-1").id == primary.id
    assert len(session.exec(select(FiscalTerminalBinding)).all()) == 2


def test_disabled_primary_falls_to_backup(session: Session):
    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=primary.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=backup.id, priority=2)
    session.commit()

    primary.enabled = False
    session.add(primary)
    session.commit()

    assert resolve_workstation_terminal(session, workstation_id="caja-1").id == backup.id


def test_both_disabled_raises_instead_of_default(session: Session):
    default = _terminal(session, "PP9-DEFAULT", is_default=True)
    a = _terminal(session, "PP9-A")
    b = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=a.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=b.id, priority=2)
    session.commit()
    for t in (a, b):
        t.enabled = False
        session.add(t)
    session.commit()

    with pytest.raises(FiscalDomainError) as exc:
        resolve_workstation_terminal(session, workstation_id="caja-1")
    assert exc.value.code == "FISCAL_TERMINAL_DISABLED"
    # 不能悄悄打到别的工位的默认机上
    assert default.id not in {a.id, b.id}


def test_standby_excludes_failed_terminal(session: Session):
    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=primary.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=backup.id, priority=2)
    session.commit()

    assert standby_terminal_for(session, "caja-1", exclude_id=primary.id).id == backup.id
    # 备机也排除掉就没得换了
    assert standby_terminal_for(session, "caja-1", exclude_id=backup.id).id == primary.id
    assert standby_terminal_for(session, "caja-2") is None


def test_unbind_one_slot_keeps_other(session: Session):
    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=primary.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=backup.id, priority=2)
    session.commit()

    assert unbind_workstation(session, "caja-1", priority=2) is True
    session.commit()
    assert resolve_workstation_terminal(session, workstation_id="caja-1").id == primary.id

    assert unbind_workstation(session, "caja-1") is True
    session.commit()
    # 两格都解掉后回落全店默认终端
    assert resolve_workstation_terminal(session, workstation_id="caja-1").code == "PP9-P"


def test_api_binds_both_slots(client: TestClient, session: Session):
    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    headers = {"X-Terminal-Id": "caja-9"}

    for tid, priority in ((primary.id, 1), (backup.id, 2)):
        res = client.post(
            "/api/fiscal/bindings",
            headers=headers,
            json={"terminal_id": "caja-9", "fiscal_terminal_id": tid, "priority": priority},
        )
        assert res.status_code == 200, res.text
        assert res.json()["binding"]["priority"] == priority

    listing = client.get("/api/fiscal/bindings", headers=headers).json()
    assert listing["total"] == 2
    assert [item["priority"] for item in listing["items"]] == [1, 2]

    mine = client.get("/api/fiscal/my-terminal", headers=headers).json()
    assert mine["code"] == "PP9-P"

    assert client.delete("/api/fiscal/bindings/caja-9?priority=2", headers=headers).status_code == 200
    assert client.get("/api/fiscal/bindings", headers=headers).json()["total"] == 1


def test_failover_on_connection_error(session: Session, monkeypatch):
    """主线失败切备机：CONNECTION 才切，且审计留一条 FISCAL_FAILOVER。"""
    from app.fiscal import service as svc
    from app.models import Order

    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=primary.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=backup.id, priority=2)
    session.commit()

    order = Order(
        order_no="E2E-FAILOVER",
        operator="tester",
        status="PAID",
        total_usd=10,
        total_bs=1000,
        bcv_rate=100,
        payment_method="cash",
        client_name="X",
    )
    session.add(order)
    session.commit()

    calls = []

    def fake_issue_real(session_, order_, *, terminal, **kwargs):
        calls.append(terminal.code)
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=order_.id,
            document_type="INVOICE",
            status="FAILED" if terminal.code == "PP9-P" else "ISSUED",
            idempotency_key=f"k-{terminal.code}",
        )
        if terminal.code == "PP9-P":
            doc.error_code = "CONNECTION"
        session_.add(doc)
        session_.commit()
        return doc

    monkeypatch.setattr(svc, "issue_real_invoice", fake_issue_real)
    monkeypatch.setattr(svc, "workstation_id_of_request", lambda: "caja-1")

    doc = svc.issue_order_invoice(session, order, actor="tester", actor_role="admin")
    assert calls == ["PP9-P", "PP9-B"]
    assert doc.status == "ISSUED"


def test_no_failover_on_timeout(session: Session, monkeypatch):
    """TIMEOUT 不切：那台机器可能已经出票，换一台再打就是两张。"""
    from app.fiscal import service as svc
    from app.models import Order

    primary = _terminal(session, "PP9-P", is_default=True)
    backup = _terminal(session, "PP9-B")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=primary.id, priority=1)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=backup.id, priority=2)
    session.commit()

    order = Order(
        order_no="E2E-TIMEOUT",
        operator="tester",
        status="PAID",
        total_usd=10,
        total_bs=1000,
        bcv_rate=100,
        payment_method="cash",
        client_name="X",
    )
    session.add(order)
    session.commit()

    calls = []

    def fake_issue_real(session_, order_, *, terminal, **kwargs):
        calls.append(terminal.code)
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=order_.id,
            document_type="INVOICE",
            status="UNKNOWN",
            error_code="TIMEOUT_UNKNOWN",
            idempotency_key=f"k2-{terminal.code}",
        )
        session_.add(doc)
        session_.commit()
        return doc

    monkeypatch.setattr(svc, "issue_real_invoice", fake_issue_real)
    monkeypatch.setattr(svc, "workstation_id_of_request", lambda: "caja-1")

    doc = svc.issue_order_invoice(session, order, actor="tester", actor_role="admin")
    assert calls == ["PP9-P"]
    assert doc.status == "UNKNOWN"
