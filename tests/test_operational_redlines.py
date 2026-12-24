"""退款、采购价和事务边界红线：关键约束必须由后端与回归测试共同守住。"""
import ast
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlmodel import Session

from app.deps import Actor
from app.models import AdminUser, Order, Product, StaffUser
from app.security import hash_password
from app.services.pos_checkout import assert_refund_redline
from app.services.purchase_receive import assert_price_anomalies, detect_price_anomalies


PROJECT_ROOT = Path(__file__).resolve().parent.parent
NO_COMMIT_SERVICE_MODULES = (
    "app/services/pos_checkout.py",
    "app/services/purchase_receive.py",
    "app/services/client_repayment.py",
)

EXPLICIT_COMMIT_SERVICE_FUNCTIONS = {
    "app/services/aging.py": {"backfill_allocations"},
    "app/services/audit.py": {"log_action"},
    "app/services/config_service.py": {"get_system_settings"},
    # _repair_legacy_weekend_lock 使用独立 Session 纠正旧版周末误锁行，
    # 必须自行 commit 才不依赖调用方的读事务。
    "app/services/fx.py": {"_persist_daily_row", "_repair_legacy_weekend_lock"},
    "app/services/idempotency.py": {"commit_idempotent"},
    "app/services/payroll_seed.py": {
        "seed_reference_parameters",
        "seed_reference_concepts",
        "seed_demo_employees",
    },
    "app/services/shifts.py": {
        "_claim_closing",
        "_abort_closing",
        "release_stale_closing",
    },
}


def _commit_calls(path: str) -> list[int]:
    source = (PROJECT_ROOT / path).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=path)
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "commit"
    ]


@pytest.mark.parametrize("module_path", NO_COMMIT_SERVICE_MODULES)
def test_no_commit_service_modules_do_not_commit(module_path):
    assert _commit_calls(module_path) == [], (
        f"{module_path} 声明为纯业务事务参与者，不得自行 commit；"
        f"违规调用行：{_commit_calls(module_path)}"
    )


def _commit_calls_by_function(path: str) -> dict[str, list[int]]:
    source = (PROJECT_ROOT / path).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=path)
    result: dict[str, list[int]] = {}

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        commit_lines = [
            child.lineno
            for child in ast.walk(node)
            if isinstance(child, ast.Call)
            and isinstance(child.func, ast.Attribute)
            and child.func.attr == "commit"
        ]
        if commit_lines:
            result[node.name] = commit_lines
    return result


@pytest.mark.parametrize(
    ("module_path", "allowed_functions"),
    sorted(EXPLICIT_COMMIT_SERVICE_FUNCTIONS.items()),
)
def test_explicit_commit_service_functions_are_allowlisted(
    module_path,
    allowed_functions,
):
    actual = _commit_calls_by_function(module_path)
    unexpected = {
        function_name: lines
        for function_name, lines in actual.items()
        if function_name not in allowed_functions
    }
    assert unexpected == {}, (
        f"{module_path} 出现未登记的服务提交入口：{unexpected}"
    )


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


def test_manager_password_can_authorize_refund(session: Session):
    session.add(
        StaffUser(
            username="qa_manager",
            password_hash=hash_password("ManagerPass1!"),
            role="manager",
            permissions_json='["pos:refund"]',
        )
    )
    session.commit()

    assert (
        assert_refund_redline(session, _order(50.0), _manager(), "ManagerPass1!")
        == "qa_manager"
    )


def test_admin_can_refund_high_value_without_second_password(session: Session):
    actor = Actor("admin", "admin", ["*"])
    assert assert_refund_redline(session, _order(500.0), actor, None) is None


def _product(cost=10.0, price=20.0, **overrides):
    values = dict(
        code="QA-PRICE-1",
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
            "code": "QA-PRICE-1",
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
    session.add(_product(cost=10.0, price=20.0, mayorista_price=12.0, mayor2_price=11.0))
    session.commit()

    anomalies = detect_price_anomalies(session, [_row(13.0)])
    assert anomalies[0]["above_sale"] is True
    assert anomalies[0]["above_tiers"] == ["Mayor 1", "Mayor 2"]
    assert anomalies[0]["requires_admin"] is True
