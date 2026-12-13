"""回款核销的计划层：FIFO、指定单优先、手改校验与退款抵扣。"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.client_repayment import plan_allocations


def _order(order_id, total, paid=0.0, due=None, no=None):
    return SimpleNamespace(
        id=order_id,
        order_no=no or f"FAC-{order_id}",
        total_usd=total,
        paid_amount_usd=paid,
        due_date=due,
    )


def test_fifo_charges_earliest_due_first():
    orders = [
        _order(1, 100, due="2026-12-31"),
        _order(2, 50, due="2026-11-01"),
        _order(3, 20, due=None),
    ]

    allocations = plan_allocations(orders, {}, Decimal("60"))

    assert [(o.id, amount) for o, amount, _ in allocations] == [(2, Decimal("50")), (1, Decimal("10"))]


def test_target_order_goes_first_then_fifo():
    orders = [_order(1, 100, due="2026-11-01"), _order(2, 100, due="2026-12-01")]

    allocations = plan_allocations(orders, {}, Decimal("30"), target_order_id=2)

    assert [(o.id, kind) for o, _, kind in allocations] == [(2, "TARGET")]


def test_refunded_debt_reduces_unpaid_amount():
    orders = [_order(1, 100, due="2026-11-01")]

    allocations = plan_allocations(orders, {1: 40.0}, Decimal("100"))

    assert allocations[0][1] == Decimal("60")


def test_paid_orders_are_skipped():
    orders = [_order(1, 100, paid=100.0), _order(2, 50, due="2026-11-01")]

    allocations = plan_allocations(orders, {}, Decimal("10"))

    assert [o.id for o, _, _ in allocations] == [2]


def test_manual_allocation_must_not_exceed_order_balance():
    orders = [_order(1, 50, due="2026-11-01")]

    with pytest.raises(HTTPException) as exc:
        plan_allocations(
            orders,
            {},
            Decimal("80"),
            manual_allocations=[{"order_id": 1, "amount_usd": "80"}],
        )

    assert exc.value.status_code == 400


def test_manual_allocation_cannot_target_foreign_order():
    with pytest.raises(HTTPException) as exc:
        plan_allocations(
            [_order(1, 50)],
            {},
            Decimal("10"),
            manual_allocations=[{"order_id": 99, "amount_usd": "10"}],
        )

    assert exc.value.status_code == 400


def test_manual_sum_cannot_exceed_received_amount():
    orders = [_order(1, 100), _order(2, 100)]

    with pytest.raises(HTTPException):
        plan_allocations(
            orders,
            {},
            Decimal("50"),
            manual_allocations=[
                {"order_id": 1, "amount_usd": "40"},
                {"order_id": 2, "amount_usd": "40"},
            ],
        )
