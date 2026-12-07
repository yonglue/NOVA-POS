"""Gastos 的「这笔钱从哪出」归属口径。

背景：过去 create_expense 只要操作者有开班，就无条件把 shift_id 挂在班次上。
结果是老板在 POS 机上付房租，关班时这笔开支被当成「收银抽屉少了钱」。
现在改为由 pay_from_shift 显式决定，默认不挂。
"""

from datetime import datetime, timezone

from sqlmodel import select

from app.models import CashRegisterSession, Expense


def _open_shift(session, operator="test_bot"):
    shift = CashRegisterSession(
        operator=operator,
        opened_by=operator,
        opening_float_usd=0.0,
        opening_float_bs=0.0,
        opened_at=datetime.now(timezone.utc).replace(tzinfo=None),
        status="OPEN",
        terminal_id="",
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift.id


def test_default_expense_is_company_account(client, session):
    """不传 pay_from_shift：属于公司账户支出，不挂班次。"""
    shift_id = _open_shift(session)
    assert shift_id  # 班次确实开着，只是不该被挂上

    response = client.post(
        "/api/expenses",
        json={"category": "Alquiler", "amount": 300.0, "description": "Alquiler local"},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["shift_id"] is None
    # 记账人取登录身份，不取请求体里自填的值
    assert data["created_by"] == "test_bot"


def test_pay_from_shift_links_open_shift(client, session):
    """显式勾选从抽屉付：挂到当前开班班次。"""
    shift_id = _open_shift(session)

    response = client.post(
        "/api/expenses",
        json={
            "category": "Varios",
            "amount": 5.0,
            "description": "Cinta adhesiva",
            "pay_from_shift": True,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["shift_id"] == shift_id


def test_update_without_flag_keeps_attribution(client, session):
    """老客户端编辑时不传开关，原归属不能被清掉。"""
    shift_id = _open_shift(session)

    created = client.post(
        "/api/expenses",
        json={
            "category": "Varios",
            "amount": 5.0,
            "description": "Bolsas",
            "pay_from_shift": True,
        },
    ).json()["data"]
    assert created["shift_id"] == shift_id

    updated = client.put(
        f"/api/expenses/{created['id']}",
        json={"category": "Varios", "amount": 7.0, "description": "Bolsas grandes"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["shift_id"] == shift_id


def test_update_false_clears_attribution(client, session):
    """明确取消勾选：归属清空，变成公司账户支出。"""
    _open_shift(session)

    created = client.post(
        "/api/expenses",
        json={
            "category": "Varios",
            "amount": 5.0,
            "description": "Guantes",
            "pay_from_shift": True,
        },
    ).json()["data"]

    updated = client.put(
        f"/api/expenses/{created['id']}",
        json={
            "category": "Varios",
            "amount": 5.0,
            "description": "Guantes",
            "pay_from_shift": False,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["shift_id"] is None

    # 库里也要真的清掉，不只是响应体
    row = session.exec(select(Expense).where(Expense.id == created["id"])).one()
    assert row.shift_id is None
