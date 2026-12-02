"""审计日志与业务必须同事务：审计写失败时业务回滚。"""

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import Expense


def test_audit_failure_rolls_back_business_write(client, session, monkeypatch):
    def get_financial_manager():
        return Actor(
            username="audit_tx_manager",
            role="manager",
            permissions=["financial:manage"],
        )

    client.app.dependency_overrides[get_current_actor] = get_financial_manager

    from app.routers import expenses

    def fail_audit(*args, **kwargs):
        raise RuntimeError("audit storage unavailable")

    monkeypatch.setattr(expenses, "log_action", fail_audit)

    response = client.post(
        "/api/expenses",
        json={
            "category": "Servicios",
            "amount": 12.34,
            "description": "AUDIT-TX-ROLLBACK",
        },
    )

    assert response.status_code == 500, response.text
    session.rollback()
    session.expire_all()
    assert session.exec(
        select(Expense).where(Expense.description == "AUDIT-TX-ROLLBACK")
    ).first() is None
