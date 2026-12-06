"""P1 工位绑定：一台收银机认一台税控机。

原来开票一律取"全店唯一默认终端"，多台收银机共用一台税控机时谁打的票分不清。
这里钉死解析顺序（显式指定 → 工位绑定 → 默认）、换绑不堆行、绑到停用的机器
必须报错而不是偷偷换一台（换机器发票号会串）。
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.fiscal.models import FiscalTerminal, FiscalTerminalBinding
from app.fiscal.service import (
    FiscalDomainError,
    bind_workstation,
    get_binding,
    resolve_workstation_terminal,
    unbind_workstation,
    upsert_terminal,
)


def _terminal(session: Session, code: str, *, enabled: bool = True, is_default: bool = False) -> FiscalTerminal:
    """建一台真实的 PP9 终端（Mock 只能由系统自动创建，不属于绑定候选）。"""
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


def test_without_binding_falls_back_to_default(session: Session):
    base = _terminal(session, "PP9-01", is_default=True)
    terminal = resolve_workstation_terminal(session, workstation_id="caja-9")
    assert terminal.code == base.code


def test_binding_wins_over_default(session: Session):
    _terminal(session, "PP9-01", is_default=True)
    hka = _terminal(session, "HKA-02")

    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=hka.id, label="Caja 1")
    session.commit()

    assert resolve_workstation_terminal(session, workstation_id="caja-1").id == hka.id
    # 另一台没绑，还是默认
    assert resolve_workstation_terminal(session, workstation_id="caja-2").code == "PP9-01"


def test_rebinding_keeps_single_row(session: Session):
    _terminal(session, "PP9-01", is_default=True)
    a = _terminal(session, "HKA-A")
    b = _terminal(session, "HKA-B")

    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=a.id)
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=b.id, label="Caja uno")
    session.commit()

    rows = session.exec(
        select(FiscalTerminalBinding).where(FiscalTerminalBinding.terminal_id == "caja-1")
    ).all()
    assert len(rows) == 1
    assert rows[0].fiscal_terminal_id == b.id
    assert rows[0].label == "Caja uno"


def test_cannot_bind_disabled_terminal(session: Session):
    dead = _terminal(session, "HKA-DEAD", enabled=False)
    with pytest.raises(FiscalDomainError) as exc:
        bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=dead.id)
    assert exc.value.code == "FISCAL_TERMINAL_DISABLED"


def test_disabled_after_binding_errors_instead_of_switching(session: Session):
    _terminal(session, "PP9-01", is_default=True)
    hka = _terminal(session, "HKA-02")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=hka.id)
    session.commit()

    hka.enabled = False
    session.add(hka)
    session.commit()

    with pytest.raises(FiscalDomainError) as exc:
        resolve_workstation_terminal(session, workstation_id="caja-1")
    assert exc.value.code == "FISCAL_TERMINAL_DISABLED"


def test_unbind_falls_back_and_is_idempotent(session: Session):
    _terminal(session, "PP9-01", is_default=True)
    hka = _terminal(session, "HKA-02")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=hka.id)
    session.commit()

    assert unbind_workstation(session, "caja-1") is True
    session.commit()
    assert get_binding(session, "caja-1") is None
    assert resolve_workstation_terminal(session, workstation_id="caja-1").code == "PP9-01"
    assert unbind_workstation(session, "caja-1") is False


def test_blank_workstation_never_matches(session: Session):
    """空工位号（旧客户端 / 测试）不能被任何绑定误伤。"""
    _terminal(session, "PP9-01", is_default=True)
    hka = _terminal(session, "HKA-02")
    bind_workstation(session, workstation_id="caja-1", fiscal_terminal_id=hka.id)
    session.commit()
    assert get_binding(session, "") is None
    assert resolve_workstation_terminal(session, workstation_id="").code == "PP9-01"


def test_bindings_api_roundtrip(client: TestClient, session: Session):
    _terminal(session, "PP9-01", is_default=True)
    hka = _terminal(session, "HKA-02")
    headers = {"X-Terminal-Id": "caja-7", "X-Terminal-Label": "Caja%207"}

    # 还没绑：my-terminal 说 bound=false，但已经能解析出默认机
    mine = client.get("/api/fiscal/my-terminal", headers=headers).json()
    assert mine["bound"] is False
    assert mine["code"] == "PP9-01"

    saved = client.post(
        "/api/fiscal/bindings",
        headers=headers,
        json={"terminal_id": "caja-7", "fiscal_terminal_id": hka.id, "label": "Caja 7"},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["binding"]["fiscal_terminal_code"] == "HKA-02"

    listing = client.get("/api/fiscal/bindings", headers=headers).json()
    assert listing["total"] == 1
    assert listing["items"][0]["terminal_id"] == "caja-7"
    assert listing["items"][0]["fiscal_terminal_code"] == "HKA-02"
    assert listing["workstation"]["bound"] is True

    mine = client.get("/api/fiscal/my-terminal", headers=headers).json()
    assert mine["bound"] is True
    assert mine["code"] == "HKA-02"

    removed = client.delete("/api/fiscal/bindings/caja-7", headers=headers)
    assert removed.status_code == 200
    assert client.get("/api/fiscal/my-terminal", headers=headers).json()["code"] == "PP9-01"

    missing = client.delete("/api/fiscal/bindings/caja-7", headers=headers)
    assert missing.status_code == 404


def test_binding_rejects_unknown_terminal(client: TestClient, session: Session):
    _terminal(session, "PP9-01", is_default=True)
    res = client.post(
        "/api/fiscal/bindings",
        json={"terminal_id": "caja-1", "fiscal_terminal_id": 999999},
    )
    assert res.status_code == 404
