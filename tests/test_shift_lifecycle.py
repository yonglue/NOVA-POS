"""多班次收银闭环：开班 / 期初备用金 / 现金流动 / 关班锁定 / 差额授权。"""

import json
from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import CashRegisterSession, Order, _VENEZUELA_TZ


def _order(**kw):
    defaults = dict(
        order_no="TK-SHIFT-0001",
        client_name="Cliente Turno",
        operator="test_bot",
        base_amount_usd=100.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=100.0,
        total_bs=90000.0,
        bcv_rate=900.0,
        payment_method="Cash_USD",
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    defaults.update(kw)
    return Order(**defaults)


def test_shift_full_cycle_expected_drawer_and_lock(client: TestClient, session: Session):
    assert client.get("/api/pos/shifts/current").json()["shift"] is None

    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 20, "opening_float_bs": 900, "notes": "Turno mañana"},
    )
    assert res.status_code == 200, res.text
    shift = res.json()["shift"]
    assert shift["status"] == "OPEN"
    assert shift["opening_float_usd"] == 20.0
    assert shift["opened_automatically"] is False
    assert shift["opening_float_pending"] is False

    # 重复开班不应开出第二个钱箱
    res = client.post("/api/pos/shifts/open", json={"opening_float_usd": 99})
    assert res.status_code == 200
    assert res.json()["shift"]["id"] == shift["id"]
    assert res.json()["shift"]["opening_float_usd"] == 20.0

    # 现金流动：存安全箱 10 USD、取 5 USD
    for payload in (
        {"movement_type": "CASH_IN", "amount": 10, "currency": "USD", "reference": "Cambio"},
        {"movement_type": "CASH_OUT", "amount": 5, "currency": "USD", "reference": "Caja chica"},
    ):
        res = client.post("/api/pos/shifts/current/movements", json=payload)
        assert res.status_code == 200, res.text

    session.add(
        _order(
            order_no="TK-SHIFT-0001",
            shift_id=shift["id"],
            payment_splits=json.dumps({"cashUsd": 100, "cashBs": 9000}),
            paid_at_sale_usd=100.0,
        )
    )
    session.commit()

    summary = client.get("/api/pos/shifts/current").json()["summary"]
    # 20 期初 + 10 存入 - 5 取出 + 100 销售 = 125 USD
    assert summary["expected_cash_drawer"]["cashUsd"] == 125.0
    # 900 期初 + 9000 销售 = 9900 Bs
    assert summary["expected_cash_drawer"]["cashBs"] == 9900.0
    assert summary["summary"]["cash_movements"]["count"] == 2

    res = client.post(
        "/api/pos/shifts/current/close",
        json={
            "actual_cash_usd": 125,
            "actual_cash_bs": 9900,
            "actual_card_pos_bs": 0,
            "actual_pago_movil_bs": 0,
            "actual_transfer_bs": 0,
            "actual_zelle_usd": 0,
            "actual_usdt_usd": 0,
        },
    )
    assert res.status_code == 200, res.text
    closed = res.json()["shift"]
    assert closed["status"] == "CLOSED"
    assert closed["closed_by"] == "test_bot"
    assert res.json()["difference_usd"] == 0

    # 已关班不能再次关；新交易会自动开新班
    assert client.post("/api/pos/shifts/current/close", json={}).status_code == 404
    assert client.get("/api/pos/shifts/current").json()["shift"] is None


def test_shift_difference_requires_authorization(client: TestClient, session: Session):
    res = client.post("/api/pos/shifts/open", json={"opening_float_usd": 0})
    shift_id = res.json()["shift"]["id"]
    session.add(
        _order(
            order_no="TK-SHIFT-0002",
            shift_id=shift_id,
            payment_splits=json.dumps({"cashUsd": 100}),
        )
    )
    session.commit()

    payload = {
        "actual_cash_usd": 95,
        "actual_cash_bs": 0,
        "actual_card_pos_bs": 0,
        "actual_pago_movil_bs": 0,
        "actual_transfer_bs": 0,
        "actual_zelle_usd": 0,
        "actual_usdt_usd": 0,
        # 审计批次4.12 #4：authorized_by 自由文本不再是授权凭证，
        # 只有真实授权（shift:manage 本人 / 管理员密码 / 员工条码）才算数。
        "authorized_by": "Gerente",
        "difference_reason": "Faltante",
    }
    res = client.post("/api/pos/shifts/current/close", json=payload)
    assert res.status_code == 200, res.text
    assert res.json()["difference_usd"] == -5.0
    # super_admin fixture 本身即授权人；落库的是验证过的账号名，不是自填文本。
    assert res.json()["shift"]["authorized_by"] == "test_bot"


def test_close_requires_missing_cash_channel(client: TestClient):
    client.post("/api/pos/shifts/open", json={"opening_float_usd": 10})
    res = client.post("/api/pos/shifts/current/close", json={"actual_cash_usd": 10})
    assert res.status_code == 400, res.text
    assert "cashBs" in res.json()["detail"]


def test_shift_list_filters_by_status(client: TestClient, session: Session):
    session.add(CashRegisterSession(status="CLOSED", opened_at="2026-11-21 08:00", closed_at="2026-11-21 16:00"))
    session.commit()
    res = client.get("/api/pos/shifts?status=closed")
    assert res.status_code == 200
    assert len(res.json()) == 1


def test_repayment_uses_original_currency_snapshot(client: TestClient, session: Session):
    from datetime import datetime, timedelta

    from app.models import ClientPaymentRecord, _VENEZUELA_TZ
    from app.services.shift_summary import compute_period_summary

    shift_id = client.post("/api/pos/shifts/open", json={}).json()["shift"]["id"]
    session.add(
        ClientPaymentRecord(
            client_name="Cliente Pago",
            amount_usd=10.0,
            payment_method="Pago_Movil",
            shift_id=shift_id,
            bcv_rate=900.0,
            original_currency="BS",
            original_amount=9000.0,
        )
    )
    session.add(
        ClientPaymentRecord(
            client_name="Cliente Mixto",
            amount_usd=10.0,
            payment_method="Pago_Mixto",
            shift_id=shift_id,
            bcv_rate=900.0,
            original_currency="USD",
            original_amount=10.0,
            payment_splits=json.dumps(
                [{"method": "CASH_BS", "amount": 4500}, {"method": "Zelle", "amount": 5}]
            ),
        )
    )
    session.commit()

    now = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    result = compute_period_summary(
        session,
        start_ve=now - timedelta(minutes=2),
        end_ve=now + timedelta(minutes=2),
        fallback_rate=999.0,
        expense_window="created_at",
        refund_mode="refund_records",
        shift_id=shift_id,
    )
    assert result["summary"]["total_repaid_usd"] == 20.0
    assert result["expected_cash_drawer"]["pagoMovil"] == 9000.0
    assert result["expected_cash_drawer"]["cashBs"] == 4500.0
    assert result["expected_cash_drawer"]["zelle"] == 5.0


def test_cashier_checkout_permission_can_open_and_close_shift(client: TestClient, session: Session):
    """收银员只有 pos:checkout，也应能独立开/关自己的钱箱，但不能看历史报表。"""
    from app.deps import Actor, get_current_actor
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cashier_bot", role="cashier", permissions=["pos:checkout"]
    )

    res = client.post("/api/pos/shifts/open", json={"opening_float_usd": 10})
    assert res.status_code == 200, res.text
    shift_id = res.json()["shift"]["id"]

    res = client.post("/api/pos/shifts/current/opening-float", json={"opening_float_usd": 20})
    assert res.status_code == 200, res.text
    assert res.json()["shift"]["opening_float_usd"] == 20.0

    assert client.get("/api/pos/shifts/current/movements").status_code == 200

    payload = {
        "actual_cash_usd": 20,
        "actual_cash_bs": 0,
        "actual_card_pos_bs": 0,
        "actual_pago_movil_bs": 0,
        "actual_transfer_bs": 0,
        "actual_zelle_usd": 0,
        "actual_usdt_usd": 0,
    }
    res = client.post("/api/pos/shifts/current/close", json=payload)
    assert res.status_code == 200, res.text
    assert res.json()["shift"]["id"] == shift_id
    assert res.json()["shift"]["closed_by"] == "cashier_bot"

    # 收银员可以打印自己刚关的班次流水
    flow = client.get(f"/api/pos/shifts/{shift_id}/flow.pdf")
    assert flow.status_code == 200, flow.text
    assert flow.content.startswith(b"%PDF")

    # 历史/报表仍然需要 shift:report
    assert client.get("/api/pos/shifts").status_code == 403


def test_cashier_cannot_print_another_operators_shift_flow(client: TestClient):
    from app.deps import Actor, get_current_actor
    from app.main import app

    shift_id = client.post(
        "/api/pos/shifts/open", json={"opening_float_usd": 10}
    ).json()["shift"]["id"]

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cashier_bot", role="cashier", permissions=["pos:checkout"]
    )
    assert client.get(f"/api/pos/shifts/{shift_id}/flow.pdf").status_code == 403
    assert client.get(f"/api/pos/shifts/{shift_id}/flow").status_code == 403


def test_shift_flow_pdf_lists_sales_and_cash(client: TestClient, session: Session):
    import fitz

    shift_id = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10, "opening_float_bs": 900},
    ).json()["shift"]["id"]
    session.add(
        _order(
            order_no="TK-FLOW-0001",
            shift_id=shift_id,
            payment_splits=json.dumps({"cashUsd": 100, "cashBs": 9000}),
        )
    )
    session.commit()
    client.post(
        "/api/pos/shifts/current/close",
        json={
            "actual_cash_usd": 110,
            "actual_cash_bs": 9900,
            "actual_card_pos_bs": 0,
            "actual_pago_movil_bs": 0,
            "actual_transfer_bs": 0,
            "actual_zelle_usd": 0,
            "actual_usdt_usd": 0,
        },
    )

    res = client.get(f"/api/pos/shifts/{shift_id}/flow.pdf")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("application/pdf")
    assert res.content.startswith(b"%PDF")
    doc = fitz.open(stream=res.content, filetype="pdf")
    text = "".join(page.get_text() for page in doc)
    assert "FLUJO DE CAJA DEL TURNO" in text
    assert "TK-FLOW-0001" in text
    assert "APERTURA" in text

    payload = client.get(f"/api/pos/shifts/{shift_id}/flow").json()
    assert payload["shift"]["id"] == shift_id
    assert payload["flow"]["rows"][0]["type"] == "APERTURA"
    assert any(row["reference"] == "TK-FLOW-0001" for row in payload["flow"]["rows"])


def test_my_shifts_only_current_cashier(client: TestClient, session: Session):
    from app.deps import Actor, get_current_actor
    from app.main import app

    session.add(
        CashRegisterSession(
            opened_at="2026-11-20 08:00:00",
            closed_at="2026-11-20 18:00:00",
            status="CLOSED",
            opened_by="cashier_bot",
            closed_by="cashier_bot",
            operator="cashier_bot",
            bcv_rate_snapshot=1,
            system_cash_usd=100,
            actual_cash_usd=90,
            total_revenue_usd=50,
        )
    )
    session.add(
        CashRegisterSession(
            opened_at="2026-11-21 08:00:00",
            closed_at="2026-11-21 18:00:00",
            status="CLOSED",
            opened_by="other_cashier",
            closed_by="other_cashier",
            operator="other_cashier",
            bcv_rate_snapshot=1,
            system_cash_usd=20,
            actual_cash_usd=20,
            total_revenue_usd=20,
        )
    )
    session.flush()

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cashier_bot", role="cashier", permissions=["pos:checkout"]
    )
    try:
        opened = client.post("/api/pos/shifts/open", json={"opening_float_usd": 10})
        assert opened.status_code == 200
        own_open_id = opened.json()["shift"]["id"]

        from app.services.receivables import business_today

        rows = client.get(
            "/api/pos/shifts/mine"
            f"?start_date=2026-11-01&end_date={business_today().strftime('%Y-%m-%d')}"
        ).json()
        ids = {row["id"] for row in rows}
        assert own_open_id in ids
        assert all(
            "cashier_bot" in {row["operator"], row["opened_by"], row["closed_by"]}
            for row in rows
        )
        closed = next(row for row in rows if row["status"] == "CLOSED")
        assert closed["difference_usd"] == -10.0
        assert not any(row["operator"] == "other_cashier" for row in rows)
    finally:
        app.dependency_overrides.pop(get_current_actor, None)


def test_open_shift_is_isolated_per_cashier(client: TestClient, session: Session):
    """每个收银员固定自己的钱箱：可同时 OPEN，current 只返回本人。"""
    from app.deps import get_current_actor, Actor
    from app.main import app
    from app.services import shifts

    a = shifts.open_shift(session, "cashier_a", opening_float_usd=10)[0]
    b = shifts.open_shift(session, "cashier_b", opening_float_usd=20)[0]
    session.commit()
    assert a.id != b.id
    assert a.status == b.status == "OPEN"

    # 同一收银员重复开班仍复用原钱箱，不会开出第二个
    again, created = shifts.open_shift(session, "cashier_a", opening_float_usd=99)
    assert created is False
    assert again.id == a.id

    assert shifts.get_open_shift(session, "cashier_a").id == a.id
    assert shifts.get_open_shift(session, "cashier_b").id == b.id
    # POS 自动开班也只复用本人的钱箱
    assert shifts.ensure_open_shift(session, "cashier_a").id == a.id

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_a", role="staff", permissions=["pos:checkout"]
        )
        current_a = client.get("/api/pos/shifts/current").json()["shift"]
        assert current_a["id"] == a.id

        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_b", role="staff", permissions=["pos:checkout"]
        )
        current_b = client.get("/api/pos/shifts/current").json()["shift"]
        assert current_b["id"] == b.id

        # A 只能关自己的钱箱，B 的 OPEN 班次不受影响
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_a", role="staff", permissions=["pos:checkout"]
        )
        res = client.post(
            "/api/pos/shifts/current/close",
            json={
                "actual_cash_usd": 10,
                "actual_cash_bs": 0,
                "actual_card_pos_bs": 0,
                "actual_pago_movil_bs": 0,
                "actual_transfer_bs": 0,
                "actual_zelle_usd": 0,
                "actual_usdt_usd": 0,
            },
        )
        assert res.status_code == 200, res.text
        assert res.json()["shift"]["id"] == a.id
        assert client.get("/api/pos/shifts/current").json()["shift"] is None

        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_b", role="staff", permissions=["pos:checkout"]
        )
        current_b = client.get("/api/pos/shifts/current").json()["shift"]
        assert current_b["id"] == b.id
    finally:
        app.dependency_overrides[get_current_actor] = original


def test_auto_open_shift_pending_float_blocks_close(client: TestClient, session: Session):
    """第一笔销售自动开班只兜底；未补期初备用金前不能关班。"""
    from app.deps import get_current_actor, Actor
    from app.main import app
    from app.services import shifts

    auto = shifts.ensure_open_shift(session, "auto_cashier")
    session.commit()
    assert auto.opened_automatically is True
    assert auto.opening_float_pending is True
    assert auto.opening_float_usd == 0.0

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="auto_cashier", role="staff", permissions=["pos:checkout"]
        )
        current = client.get("/api/pos/shifts/current").json()["shift"]
        assert current["opened_automatically"] is True
        assert current["opening_float_pending"] is True
        assert current["notes"].startswith("Apertura automática")

        blocked = client.post(
            "/api/pos/shifts/current/close",
            json={
                "actual_cash_usd": 0,
                "actual_cash_bs": 0,
                "actual_card_pos_bs": 0,
                "actual_pago_movil_bs": 0,
                "actual_transfer_bs": 0,
                "actual_zelle_usd": 0,
                "actual_usdt_usd": 0,
            },
        )
        assert blocked.status_code == 409, blocked.text
        assert "fondo" in blocked.json()["detail"].lower()

        # 显式补录期初后解除待补，自动开班历史仍保留
        updated = client.post(
            "/api/pos/shifts/current/opening-float",
            json={"opening_float_usd": 10, "opening_float_bs": 0},
        )
        assert updated.status_code == 200, updated.text
        shift = updated.json()["shift"]
        assert shift["opening_float_pending"] is False
        assert shift["opened_automatically"] is True
        assert shift["opening_float_usd"] == 10.0

        closed = client.post(
            "/api/pos/shifts/current/close",
            json={
                "actual_cash_usd": 10,
                "actual_cash_bs": 0,
                "actual_card_pos_bs": 0,
                "actual_pago_movil_bs": 0,
                "actual_transfer_bs": 0,
                "actual_zelle_usd": 0,
                "actual_usdt_usd": 0,
            },
        )
        assert closed.status_code == 200, closed.text
        assert closed.json()["shift"]["status"] == "CLOSED"
        assert closed.json()["shift"]["opened_automatically"] is True
        assert closed.json()["shift"]["opening_float_pending"] is False
    finally:
        app.dependency_overrides[get_current_actor] = original


def test_manager_can_proxy_open_shift_without_changing_owner(client: TestClient, session: Session):
    """后台代管：可代补期初、代记现金、代关班；钱箱仍归收银员，操作人单独留痕。"""
    from app.deps import get_current_actor, Actor
    from app.main import app
    from app.models import AuditLog, CashMovement
    from app.services import shifts
    from sqlmodel import select

    proxy_shift = shifts.ensure_open_shift(session, "cashier_proxy")
    session.commit()
    assert proxy_shift.opening_float_pending is True

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="manager_proxy", role="manager", permissions=["shift:manage"]
        )
        listed = client.get("/api/pos/shifts/open")
        assert listed.status_code == 200, listed.text
        ids = {row["id"] for row in listed.json()["shifts"]}
        assert proxy_shift.id in ids

        detail = client.get(f"/api/pos/shifts/{proxy_shift.id}/summary")
        assert detail.status_code == 200, detail.text
        assert detail.json()["shift"]["operator"] == "cashier_proxy"

        # 只有代管权限也必须能看历史列表和逐笔流水，否则后台页面无法独立工作。
        history = client.get("/api/pos/shifts")
        assert history.status_code == 200, history.text
        flow = client.get(f"/api/pos/shifts/{proxy_shift.id}/flow")
        assert flow.status_code == 200, flow.text

        updated = client.post(
            f"/api/pos/shifts/{proxy_shift.id}/opening-float",
            json={"opening_float_usd": 12, "opening_float_bs": 0},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["shift"]["opening_float_pending"] is False
        assert updated.json()["shift"]["operator"] == "cashier_proxy"
        assert updated.json()["summary"]["expected_cash_drawer"]["cashUsd"] == 12.0

        movement = client.post(
            f"/api/pos/shifts/{proxy_shift.id}/movements",
            json={"movement_type": "CASH_IN", "amount": 5, "currency": "USD"},
        )
        assert movement.status_code == 200, movement.text
        stored_movement = session.exec(
            select(CashMovement).where(CashMovement.shift_id == proxy_shift.id)
        ).one()
        assert stored_movement.created_by == "manager_proxy"

        closed = client.post(
            f"/api/pos/shifts/{proxy_shift.id}/close",
            json={
                "actual_cash_usd": 17,
                "actual_cash_bs": 0,
                "actual_card_pos_bs": 0,
                "actual_pago_movil_bs": 0,
                "actual_transfer_bs": 0,
                "actual_zelle_usd": 0,
                "actual_usdt_usd": 0,
                "notes": "Cierre por supervisor",
            },
        )
        assert closed.status_code == 200, closed.text
        assert closed.json()["shift"]["status"] == "CLOSED"
        assert closed.json()["shift"]["operator"] == "cashier_proxy"
        assert closed.json()["shift"]["closed_by"] == "manager_proxy"
        assert closed.json()["difference_usd"] == 0

        acta = client.get(f"/api/pos/shift-records/{proxy_shift.id}/pdf")
        assert acta.status_code == 200, acta.text
        assert "pdf" in acta.headers.get("content-type", "")

        actions = session.exec(
            select(AuditLog.action).where(
                AuditLog.username == "manager_proxy",
                AuditLog.action.in_(
                    ["SHIFT_OPENING_FLOAT_PROXY", "SHIFT_CASH_MOVEMENT_PROXY", "SHIFT_CLOSE_PROXY"]
                ),
            )
        ).all()
        assert set(actions) == {
            "SHIFT_OPENING_FLOAT_PROXY",
            "SHIFT_CASH_MOVEMENT_PROXY",
            "SHIFT_CLOSE_PROXY",
        }

        # 只有收银员权限不能看全部班次，也不能代操作
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="cashier_proxy", role="staff", permissions=["pos:checkout"]
        )
        assert client.get("/api/pos/shifts/open").status_code == 403
        denied = client.post(
            f"/api/pos/shifts/{proxy_shift.id}/opening-float",
            json={"opening_float_usd": 1, "opening_float_bs": 0},
        )
        assert denied.status_code == 403
    finally:
        app.dependency_overrides[get_current_actor] = original


def test_manager_can_proxy_open_shift_for_cashier(client: TestClient, session: Session):
    """管理员可为指定收银员代开班：归属收银员，执行人留痕，已有 OPEN 则拒绝。"""
    from app.deps import get_current_actor, Actor
    from app.main import app
    from app.models import AuditLog, StaffUser
    from sqlmodel import select

    session.add(
        StaffUser(
            username="proxy_open_cashier",
            password_hash="x",
            role="staff",
            permissions_json='["pos:access", "pos:checkout"]',
        )
    )
    session.add(
        StaffUser(
            username="proxy_no_caja",
            password_hash="x",
            role="staff",
            permissions_json='["pos:access"]',
        )
    )
    session.commit()

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="manager_open_proxy", role="manager", permissions=["shift:manage"]
        )
        candidates = client.get("/api/pos/shifts/cashiers")
        assert candidates.status_code == 200, candidates.text
        names = {row["username"] for row in candidates.json()["cashiers"]}
        assert "proxy_open_cashier" in names
        assert "proxy_no_caja" not in names

        res = client.post(
            "/api/pos/shifts/open-proxy",
            json={
                "operator": "proxy_open_cashier",
                "opening_float_usd": 12,
                "opening_float_bs": 0,
                "notes": "Apertura por supervisor",
            },
        )
        assert res.status_code == 200, res.text
        shift = res.json()["shift"]
        assert shift["operator"] == "proxy_open_cashier"
        assert shift["opened_by"] == "manager_open_proxy"
        assert shift["opening_float_usd"] == 12.0
        assert shift["opening_float_pending"] is False
        assert shift["opened_automatically"] is False

        # 同一收银员已有 OPEN 时不能再开第二个钱箱。
        duplicate = client.post(
            "/api/pos/shifts/open-proxy",
            json={"operator": "proxy_open_cashier", "opening_float_usd": 99},
        )
        assert duplicate.status_code == 409, duplicate.text

        # 没有收银权限的账号不能被代开。
        denied = client.post(
            "/api/pos/shifts/open-proxy",
            json={"operator": "proxy_no_caja", "opening_float_usd": 1},
        )
        assert denied.status_code == 400, denied.text

        action = session.exec(
            select(AuditLog.action).where(AuditLog.action == "SHIFT_OPEN_PROXY")
        ).first()
        assert action == "SHIFT_OPEN_PROXY"
    finally:
        app.dependency_overrides[get_current_actor] = original


def test_daily_close_blocks_open_shifts_and_builds_pdf(client: TestClient, session: Session):
    """日汇总只允许在当天班次全关后生成，并保留每班次归属。"""
    from app.models import AuditLog, CashRegisterSession
    from app.services.receivables import business_today
    from sqlmodel import select

    day = business_today().strftime("%Y-%m-%d")
    base = dict(
        opened_at=f"{day} 09:00:00",
        closed_at=f"{day} 18:00:00",
        status="CLOSED",
        opened_by="cashier_day",
        closed_by="cashier_day",
        operator="cashier_day",
        bcv_rate_snapshot=1.0,
        total_revenue_usd=100.0,
        total_base_amount_usd=100.0,
        system_cash_usd=100.0,
        actual_cash_usd=100.0,
    )
    session.add(CashRegisterSession(**base))
    session.add(
        CashRegisterSession(
            **{
                **base,
                "opened_at": f"{day} 10:00:00",
                "operator": "cashier_day2",
                "opened_by": "cashier_day2",
                "closed_by": "cashier_day2",
                "total_revenue_usd": 50.0,
                "total_base_amount_usd": 50.0,
                "total_iva_amount_usd": 0.0,
                "system_cash_usd": 50.0,
                "actual_cash_usd": 45.0,
            }
        )
    )
    open_shift = CashRegisterSession(
        opened_at=f"{day} 19:00:00",
        closed_at=None,
        status="OPEN",
        opened_by="cashier_open",
        operator="cashier_open",
        bcv_rate_snapshot=1.0,
    )
    session.add(open_shift)
    session.commit()

    pending = client.get(f"/api/pos/day-close?date={day}")
    assert pending.status_code == 200, pending.text
    assert pending.json()["open_shift_count"] == 1
    assert pending.json()["can_close"] is False

    blocked = client.post(f"/api/pos/day-close?date={day}")
    assert blocked.status_code == 409, blocked.text
    assert "turnos abiertos" in blocked.json()["detail"]

    session.delete(open_shift)
    session.commit()

    res = client.post(f"/api/pos/day-close?date={day}")
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["closed_shift_count"] == 2
    assert payload["total_revenue_usd"] == 150.0
    assert payload["system_total_usd"] == 150.0
    assert payload["actual_total_usd"] == 145.0
    assert payload["difference_usd"] == -5.0
    assert {row["operator"] for row in payload["shifts"]} == {"cashier_day", "cashier_day2"}

    pdf = client.get(f"/api/pos/day-close/pdf?date={day}")
    assert pdf.status_code == 200, pdf.text
    assert "pdf" in pdf.headers.get("content-type", "")
    import fitz

    pdf_text = "".join(page.get_text() for page in fitz.open(stream=pdf.content, filetype="pdf"))
    assert "$" not in pdf_text

    action = session.exec(
        select(AuditLog.action).where(AuditLog.action == "DAILY_CLOSE")
    ).first()
    assert action == "DAILY_CLOSE"
