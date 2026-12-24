"""POS 低于成本价授权红线：后端不能信任前端 forced-bypass。"""

import pytest
from fastapi import HTTPException
from sqlmodel import Session

from app.deps import Actor
from app.models import AdminUser, Product, StaffUser
from app.schemas import POSItemPayload
from app.security import hash_password
from app.services.pos_checkout import assert_price_redlines


def _product(**overrides):
    values = dict(
        code="QA-COST-1",
        name="Producto QA",
        brand="GENERAL",
        stock=20,
        price=20.0,
        cost_price=10.0,
        packaging_qty=12,
    )
    values.update(overrides)
    return Product(**values)


def test_above_cost_needs_no_approval(session: Session):
    session.add(_product())
    session.commit()

    actor = Actor("cajero", "cashier", ["pos:access", "pos:checkout"])
    item = POSItemPayload(code="QA-COST-1", name="Producto QA", brand="GENERAL", quantity=1, price=12.0)

    assert assert_price_redlines(session, [item], None, actor) is None


def test_cashier_below_cost_requires_manager_password(session: Session):
    session.add(_product())
    session.add(AdminUser(username="qa_admin", password_hash=hash_password("AdminPass1!"), role="super_admin"))
    session.commit()

    cashier = Actor("cajero", "cashier", ["pos:access", "pos:checkout"])
    item = POSItemPayload(code="QA-COST-1", name="Producto QA", brand="GENERAL", quantity=1, price=5.0)

    with pytest.raises(HTTPException) as exc:
        assert_price_redlines(session, [item], None, cashier)
    assert exc.value.status_code == 403

    # 伪造的旧前端 bypass 字符串不是有效密码，必须继续拒绝
    with pytest.raises(HTTPException) as exc:
        assert_price_redlines(session, [item], "forced-bypass", cashier)
    assert exc.value.status_code == 403

    assert assert_price_redlines(session, [item], "AdminPass1!", cashier) == "qa_admin"


def test_manager_with_discount_permission_can_confirm_without_second_password(session: Session):
    session.add(_product())
    session.commit()

    manager = Actor("gerente", "manager", ["pos:access", "pos:checkout", "pos:discount"])
    item = POSItemPayload(code="QA-COST-1", name="Producto QA", brand="GENERAL", quantity=1, price=5.0)

    assert assert_price_redlines(session, [item], None, manager) == "gerente"


def test_packaging_cost_is_compared_per_sales_unit(session: Session):
    session.add(_product(cost_price=10.0, packaging_qty=12))
    session.commit()

    cashier = Actor("cajero", "cashier", ["pos:access", "pos:checkout"])
    item = POSItemPayload(
        code="QA-COST-1",
        name="Producto QA",
        brand="GENERAL",
        quantity=1,
        price=50.0,
        unit_code="box",
    )

    # 一箱成本 120，卖 50 必须拦截
    with pytest.raises(HTTPException) as exc:
        assert_price_redlines(session, [item], None, cashier)
    assert exc.value.status_code == 403
