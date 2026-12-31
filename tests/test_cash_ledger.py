"""Gaveta 全局钱箱流水看板：汇总、筛选、差异提示与权限。"""

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import CashMovement
from app.services import shifts


def _open(client):
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 100.0, "opening_float_bs": 0.0},
    )
    assert res.status_code == 200, res.text
    return res.json()["shift"]


def _add_movement(client, **payload):
    res = client.post("/api/pos/shifts/current/movements", json=payload)
    assert res.status_code == 200, res.text
    return res.json()


def _seed(client, session):
    opened = _open(client)
    _add_movement(
        client,
        movement_type="CASH_IN",
        category="DEPOSIT",
        amount=50,
        currency="USD",
        reference="ING-01",
    )
    _add_movement(
        client,
        movement_type="CASH_OUT",
        category="WITHDRAWAL",
        amount=20,
        currency="USD",
        reference="RET-01",
    )
    _add_movement(
        client,
        movement_type="CASH_IN",
        category="CHANGE",
        amount=3600,
        currency="BS",
        reference="VUELTO-01",
    )

    closed = shifts.ensure_open_shift(session, "cashier_diff")
    closed.status = "CLOSED"
    closed.closed_at = closed.opened_at
    closed.terminal_id = "caja-2"
    closed.terminal_label = "Caja 2"
    closed.system_cash_usd = 100.0
    closed.actual_cash_usd = 90.0
    closed.system_cash_bs = 0.0
    closed.actual_cash_bs = 0.0
    closed.bcv_rate_snapshot = 36.0
    closed.difference_reason = "Faltante de prueba"
    session.add(closed)
    session.commit()
    return opened, closed


def test_cash_ledger_summary_movements_and_shifts(client, session):
    opened, closed = _seed(client, session)
    day = opened["opened_at"][:10]

    res = client.get(f"/api/pos/cash-ledger?start_date={day}&end_date={day}")
    assert res.status_code == 200, res.text
    data = res.json()

    summary = data["summary"]
    assert summary["entries_usd"] == 50.0
    assert summary["exits_usd"] == 20.0
    assert summary["net_usd"] == 30.0
    assert summary["entries_bs"] == 3600.0
    assert summary["exits_bs"] == 0.0
    assert summary["net_bs"] == 3600.0
    assert summary["attention_count"] == 1
    assert summary["open_count"] == 1
    assert summary["movement_count"] == 3
    assert summary["shift_count"] == 2
    shift_summary = data["shift_summary"]
    assert shift_summary["closed_count"] == 1
    assert shift_summary["expected_usd"] == 100.0
    assert shift_summary["actual_usd"] == 90.0
    assert shift_summary["difference_usd"] == -10.0

    assert [m["category"] for m in data["movements"]].count("DEPOSIT") == 1
    assert all(len(m["at"]) == 19 for m in data["movements"])
    closed_row = next(row for row in data["shifts"] if row["id"] == closed.id)
    assert closed_row["status"] == "CLOSED"
    assert closed_row["difference_usd"] == -10.0
    assert closed_row["terminal_label"] == "Caja 2"
    open_row = next(row for row in data["shifts"] if row["id"] == opened["id"])
    assert open_row["status"] == "OPEN"
    assert open_row["actual_usd"] is None
    assert open_row["difference_usd"] is None

    facet_ops = {item["value"] for item in data["facets"]["operators"]}
    assert {"test_bot", "cashier_diff"} <= facet_ops
    facet_terminals = {item["value"] for item in data["facets"]["terminals"]}
    assert "caja-2" in facet_terminals


def test_cash_ledger_filters_and_attention_banner(client, session):
    opened, _ = _seed(client, session)
    day = opened["opened_at"][:10]
    base = f"/api/pos/cash-ledger?start_date={day}&end_date={day}"

    data = client.get(base + "&movement_type=CASH_OUT").json()
    assert data["summary"]["movement_count"] == 1
    assert data["summary"]["entries_usd"] == 0.0
    assert data["summary"]["net_usd"] == -20.0
    assert data["summary"]["shift_count"] == 2

    data = client.get(base + "&category=DEPOSIT").json()
    assert data["summary"]["movement_count"] == 1
    assert data["movements"][0]["reference"] == "ING-01"

    data = client.get(base + "&currency=BS").json()
    assert data["summary"]["movement_count"] == 1
    assert data["summary"]["entries_bs"] == 3600.0

    data = client.get(base + "&terminal_id=caja-2").json()
    assert data["summary"]["shift_count"] == 1
    assert data["summary"]["attention_count"] == 1
    assert data["summary"]["movement_count"] == 0
    assert {item["value"] for item in data["facets"]["terminals"]} >= {"caja-2"}

    data = client.get(base + "&operator=cashier_diff").json()
    assert data["summary"]["shift_count"] == 1
    assert data["summary"]["open_count"] == 0

    data = client.get(base + "&only_difference=true").json()
    assert data["summary"]["shift_count"] == 1
    assert data["summary"]["attention_count"] == 1
    assert data["summary"]["movement_count"] == 0

    data = client.get(base + "&status=OPEN").json()
    assert data["summary"]["shift_count"] == 1
    assert data["summary"]["open_count"] == 1
    assert data["summary"]["attention_count"] == 0
    assert data["summary"]["movement_count"] == 3

    # 合并旧「历史」的搜索能力：按收银员 / 差额原因 / 终端搜索。
    data = client.get(base + "&q=Faltante").json()
    assert data["summary"]["shift_count"] == 1
    assert data["shifts"][0]["operator"] == "cashier_diff"
    assert data["summary"]["movement_count"] == 0
    assert client.get(base + "&q=no-existe-xyz").json()["summary"]["shift_count"] == 0


def test_cash_ledger_exports_csv_for_shifts_and_movements(client, session):
    opened, _ = _seed(client, session)
    day = opened["opened_at"][:10]
    base = f"/api/pos/cash-ledger/export?start_date={day}&end_date={day}"

    res = client.get(base + "&view=shifts")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("text/csv")
    body = res.content.decode("utf-8-sig")
    assert body.splitlines()[0].startswith("ID;Estado;Operador;Terminal")
    assert "cashier_diff" in body
    assert "Faltante de prueba" in body
    assert "90.00" in body and "-10.00" in body

    res = client.get(base + "&view=movements&category=DEPOSIT")
    assert res.status_code == 200, res.text
    body = res.content.decode("utf-8-sig")
    assert body.splitlines()[0].startswith("ID;Caja;Fecha / Hora;Operador")
    assert "DEPOSIT" in body and "ING-01" in body
    assert "RET-01" not in body
    assert len(body.strip().splitlines()) == 2

    res = client.get(base + "&view=shifts&terminal_id=caja-2")
    body = res.content.decode("utf-8-sig")
    assert "cashier_diff" in body
    assert "test_bot" not in body

    assert client.get(base + "&view=invalid").status_code == 400


def test_cash_ledger_validates_filters_and_permissions(client, session):
    opened, _ = _seed(client, session)
    day = opened["opened_at"][:10]
    base = f"/api/pos/cash-ledger?start_date={day}&end_date={day}"

    assert client.get("/api/pos/cash-ledger?start_date=2026-13-99").status_code == 400
    assert client.get(f"/api/pos/cash-ledger?start_date={day}&end_date=2020-01-01").status_code == 400
    assert client.get(base + "&category=INVALID").status_code == 400
    assert client.get(base + "&movement_type=INVALID").status_code == 400
    assert client.get(base + "&currency=EUR").status_code == 400

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_plain", role="cashier", permissions=["pos:checkout"]
        )
        res = client.get(base)
        assert res.status_code == 403, res.text

        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_diff", role="cashier", permissions=["shift:manage"]
        )
        res = client.get(base)
        assert res.status_code == 200, res.text
        own = res.json()
        assert own["summary"]["shift_count"] == 1
        assert own["shifts"][0]["operator"] == "cashier_diff"
        assert own["summary"]["movement_count"] == 0
    finally:
        app.dependency_overrides[get_current_actor] = original
