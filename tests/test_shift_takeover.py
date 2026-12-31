"""坏机接管（TRASPASO）与后台强制关班：源班截账、目标班续段、审计留痕。"""

from sqlmodel import select

from app.models import AuditLog, CashRegisterSession


def _open(client, terminal="CAJA-A", float_usd="20"):
    r = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": float_usd},
        headers={"X-Terminal-Id": terminal},
    )
    assert r.status_code == 200, r.text
    return r.json()["shift"]["id"]


def test_takeover_requires_counted_float_or_explicit_empty(client, session):
    shift_id = _open(client, "CAJA-A")
    # 目标终端不计数额、又不勾选空箱：拒绝
    r = client.post(
        f"/api/pos/shifts/{shift_id}/takeover",
        json={"opening_float_usd": "0", "opening_float_bs": "0"},
        headers={"X-Terminal-Id": "CAJA-B"},
    )
    assert r.status_code == 400, r.text
    session.expire_all()
    assert session.get(CashRegisterSession, shift_id).status == "OPEN"

    # 同终端不能接管自己
    r = client.post(
        f"/api/pos/shifts/{shift_id}/takeover",
        json={"opening_float_usd": "20"},
        headers={"X-Terminal-Id": "CAJA-A"},
    )
    assert r.status_code == 400, r.text


def test_takeover_closes_source_without_arqueo_and_opens_segment(
    client, session
):
    shift_id = _open(client, "CAJA-A", "20")
    r = client.post(
        f"/api/pos/shifts/{shift_id}/takeover",
        json={"opening_empty": True, "notes": "caja 1 no enciende"},
        headers={"X-Terminal-Id": "CAJA-B"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    new_shift = body["shift"]
    assert new_shift["status"] == "OPEN"
    assert new_shift["terminal_id"] == "CAJA-B"
    assert new_shift["handover_from_id"] == shift_id
    assert new_shift["opened_by"] == "test_bot"
    assert new_shift["operator"] == "test_bot"
    assert new_shift["opening_float_usd"] == 0.0
    assert new_shift["opening_counted"] is True
    assert body["takeover"]["source_shift_id"] == shift_id
    assert body["takeover"]["source_summary"]["close_reason"] == "TRASPASO"
    assert body["takeover"]["source_summary"]["no_arqueo"] is True

    session.expire_all()
    source = session.get(CashRegisterSession, shift_id)
    assert source.status == "CLOSED"
    assert source.close_reason == "TRASPASO"
    assert source.actual_cash_usd == 0.0
    assert source.actual_cash_bs == 0.0
    assert source.closed_by == "test_bot"
    assert "caja 1 no enciende" in source.difference_reason

    # 目标终端 current 返回新班，且新班 summary 标记为接管段
    cur = client.get("/api/pos/shifts/current", headers={"X-Terminal-Id": "CAJA-B"})
    assert cur.status_code == 200, cur.text
    assert cur.json()["shift"]["id"] == new_shift["id"]
    assert cur.json()["shift"]["handover_from_id"] == shift_id

    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "SHIFT_TAKEOVER")
    ).all()
    assert len(logs) == 1
    assert "CAJA-A" in logs[0].details and "CAJA-B" in logs[0].details

    # 源班截账 PDF 走「部分截账」分支且不报错；源班 flow 暴露 TRASPASO
    pdf = client.get(f"/api/pos/shift-records/{shift_id}/pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.content.startswith(b"%PDF")
    source_flow = client.get(f"/api/pos/shifts/{shift_id}/flow")
    assert source_flow.status_code == 200, source_flow.text
    assert source_flow.json()["shift"]["close_reason"] == "TRASPASO"
    new_flow = client.get(f"/api/pos/shifts/{new_shift['id']}/flow")
    assert new_flow.status_code == 200, new_flow.text
    assert new_flow.json()["shift"]["handover_from"]["terminal_id"] == "CAJA-A"


def test_takeover_with_counted_float_sets_new_open_amounts(client, session):
    shift_id = _open(client, "CAJA-A", "20")
    r = client.post(
        f"/api/pos/shifts/{shift_id}/takeover",
        json={"opening_float_usd": "50", "opening_float_bs": "1000"},
        headers={"X-Terminal-Id": "CAJA-B"},
    )
    assert r.status_code == 200, r.text
    new_shift = r.json()["shift"]
    assert new_shift["opening_float_usd"] == 50.0
    assert new_shift["opening_float_bs"] == 1000.0


def test_force_close_from_admin_leaves_no_ghost_shift(client, session):
    shift_id = _open(client, "CAJA-A")
    r = client.post(
        f"/api/pos/shifts/{shift_id}/force-close",
        json={"reason": "equipo quemado"},
        headers={"X-Terminal-Id": "CAJA-ADMIN"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["shift"]["status"] == "CLOSED"
    assert body["shift"]["close_reason"] == "TRASPASO"
    assert body["close_reason"] == "TRASPASO"
    assert body["summary"]["no_arqueo"] is True
    assert body["summary"]["close_reason"] == "TRASPASO"

    session.expire_all()
    closed = session.get(CashRegisterSession, shift_id)
    assert closed.closed_by == "test_bot"
    assert closed.close_reason == "TRASPASO"
    assert "equipo quemado" in closed.difference_reason

    # 管理端不再显示 OPEN 幽灵班
    cur = client.get("/api/pos/shifts/current", headers={"X-Terminal-Id": "CAJA-A"})
    assert cur.status_code == 200
    assert cur.json()["shift"] is None

    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "SHIFT_FORCE_CLOSE")
    ).all()
    assert len(logs) == 1
    assert "equipo quemado" in logs[0].details
