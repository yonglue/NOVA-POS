"""终端号漂移修复（认领抽屉）的可证伪测试。"""
from sqlmodel import Session, select

from app.models import AuditLog, CashRegisterSession


def test_shift_terminal_drift_then_reclaim(client, session):
    # 1. 终端 A 开班
    r = client.post("/api/pos/shifts/open", json={"opening_float_usd": "20"},
                    headers={"X-Terminal-Id": "CAJA-A"})
    assert r.status_code == 200, r.text
    shift_id = r.json()["shift"]["id"]

    # 2. 终端 B（新终端号，模拟 localStorage 漂移）看日结：
    #    本终端未开班，但必须带回「钱箱在终端 A」的信息
    r = client.get("/api/pos/cash-close", headers={"X-Terminal-Id": "CAJA-B"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("shift") is None
    other = body.get("other_terminal")
    assert other and other["shift_id"] == shift_id
    assert other["terminal_id"] == "CAJA-A"

    # shifts/current 同样带出 other_terminal
    r = client.get("/api/pos/shifts/current", headers={"X-Terminal-Id": "CAJA-B"})
    assert r.status_code == 200, r.text
    assert r.json()["shift"] is None
    assert r.json()["other_terminal"]["terminal_id"] == "CAJA-A"

    # 3. 认领到终端 B
    r = client.post("/api/pos/shifts/current/reclaim", headers={"X-Terminal-Id": "CAJA-B"})
    assert r.status_code == 200, r.text
    assert r.json()["shift"]["terminal_id"] == "CAJA-B"

    session.expire_all()
    shift = session.get(CashRegisterSession, shift_id)
    assert shift.terminal_id == "CAJA-B"
    # 审计留痕
    logs = session.exec(select(AuditLog).where(
        AuditLog.action == "SHIFT_TERMINAL_RECLAIM")).all()
    assert len(logs) == 1
    assert "CAJA-B" in logs[0].details

    # 4. 认领后终端 B 能正常查到当前班次（不再显示未开班）
    r = client.get("/api/pos/cash-close", headers={"X-Terminal-Id": "CAJA-B"})
    assert r.status_code == 200
    assert r.json().get("shift") is not None
    assert r.json().get("other_terminal") in (None, {})

    # 5. 幂等：再次认领返回同一笔班次
    r = client.post("/api/pos/shifts/current/reclaim", headers={"X-Terminal-Id": "CAJA-B"})
    assert r.status_code == 200
    assert r.json()["shift"]["id"] == shift_id


def test_reclaim_without_any_open_shift_404(client, session):
    r = client.post("/api/pos/shifts/current/reclaim", headers={"X-Terminal-Id": "CAJA-X"})
    assert r.status_code == 404


def test_reclaim_error_when_terminal_unknown(client, session):
    client.post("/api/pos/shifts/open", json={"opening_float_usd": "1"},
                headers={"X-Terminal-Id": "CAJA-A"})
    # 不带终端头（旧客户端/无头请求）无法认领，给 400 而不是误绑
    r = client.post("/api/pos/shifts/current/reclaim")
    assert r.status_code == 400
