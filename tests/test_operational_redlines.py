"""退款与采购价红线：阈值必须由后端判定，不能信任前端。"""
import pytest
from fastapi import HTTPException
from sqlmodel import Session

from app.deps import Actor
from app.models import AdminUser, Order, Product
from app.security import hash_password
from app.services.pos_checkout import assert_refund_redline
from app.services.purchase_receive import assert_price_anomalies, detect_price_anomalies


def _order(total: float) -> Order:
    return Order(
        order_no="QA-REFUND-1",
        client_name="Cliente QA",
        operator="qa",
        total_usd=total,
        total_bs=total * 10,
        bcv_rate=10,
        payment_method="Cash_USD",
    )


def _manager() -> Actor:
    return Actor("gerente", "manager", ["pos:refund"])


def test_high_value_refund_requires_admin_password(session: Session):
    session.add(AdminUser(username="qa_admin", password_hash=hash_password("AdminPass1!"), role="super_admin"))
    session.commit()

    with pytest.raises(HTTPException) as exc:
        assert_refund_redline(session, _order(150.0), _manager(), None)
    assert exc.value.status_code == 403

    assert assert_refund_redline(session, _order(150.0), _manager(), "AdminPass1!") == "qa_admin"


def test_small_refund_also_requires_admin_password(session: Session):
    session.add(AdminUser(username="qa_admin", password_hash=hash_password("AdminPass1!"), role="super_admin"))
    session.commit()

    with pytest.raises(HTTPException) as exc:
        assert_refund_redline(session, _order(50.0), _manager(), None)
    assert exc.value.status_code == 403

    assert assert_refund_redline(session, _order(50.0), _manager(), "AdminPass1!") == "qa_admin"


def test_admin_can_refund_high_value_without_second_password(session: Session):
    actor = Actor("admin", "admin", ["*"])
    assert assert_refund_redline(session, _order(500.0), actor, None) is None


def _product(cost=10.0, price=20.0, **overrides):
    values = dict(
        oem="QA-PRICE-1",
        name="Producto QA",
        brand="GENERAL",
        stock=10,
        price=price,
        cost_price=cost,
    )
    values.update(overrides)
    return Product(**values)


def _row(unit_price: float):
    return {
        "item": {
            "oem": "QA-PRICE-1",
            "name": "Producto QA",
            "brand": "GENERAL",
            "unit_price": unit_price,
        }
    }


def test_purchase_price_within_range_needs_no_confirmation(session: Session):
    session.add(_product())
    session.commit()
    assert detect_price_anomalies(session, [_row(11.0)]) == []
    assert assert_price_anomalies(session, [_row(11.0)], _manager(), False, None) is None


def test_purchase_price_warning_needs_confirmation_but_not_password(session: Session):
    session.add(_product())
    session.commit()

    anomalies = detect_price_anomalies(session, [_row(14.0)])
    assert len(anomalies) == 1
    assert anomalies[0]["requires_admin"] is False

    with pytest.raises(HTTPException) as exc:
        assert_price_anomalies(session, [_row(14.0)], _manager(), False, None)
    assert exc.value.status_code == 409
    assert exc.value.detail["code"] == "PURCHASE_PRICE_ANOMALY"

    assert assert_price_anomalies(session, [_row(14.0)], _manager(), True, None) is None


def test_purchase_price_severe_needs_admin_password(session: Session):
    session.add(_product())
    session.add(AdminUser(username="qa_admin2", password_hash=hash_password("AdminPass2!"), role="super_admin"))
    session.commit()

    anomalies = detect_price_anomalies(session, [_row(16.0)])
    assert anomalies[0]["requires_admin"] is True

    with pytest.raises(HTTPException) as exc:
        assert_price_anomalies(session, [_row(16.0)], _manager(), True, None)
    assert exc.value.status_code == 409
    assert exc.value.detail["code"] == "PURCHASE_PRICE_REQUIRES_ADMIN"

    assert assert_price_anomalies(session, [_row(16.0)], _manager(), True, "AdminPass2!") == "qa_admin2"


def test_purchase_price_above_sale_requires_admin(session: Session):
    session.add(_product(cost=10.0, price=20.0))
    session.commit()

    anomalies = detect_price_anomalies(session, [_row(22.0)])
    assert anomalies[0]["above_sale"] is True
    assert anomalies[0]["requires_admin"] is True


def test_purchase_price_above_wholesale_or_special_requires_admin(session: Session):
    session.add(_product(cost=10.0, price=20.0, mayorista_price=12.0, taller_price=11.0))
    session.commit()

    anomalies = detect_price_anomalies(session, [_row(13.0)])
    assert anomalies[0]["above_sale"] is True
    assert anomalies[0]["above_tiers"] == ["Mayorista", "Especial"]
    assert anomalies[0]["requires_admin"] is True
