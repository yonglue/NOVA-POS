"""2026-12-18 数据闭环审计：班次/退款修复的回归测试。

覆盖：
- F01 OPEN 班次不能再有 closed_at 默认值；OPEN summary 不能被 closed_at 截断
- H2 未付款赊销单退款不能给 other 渠道/wholesale_credit 加钱
- H3 非现金退款必须挂发生时的 OPEN 班次
- H4 shift_id IS NULL 的公司账户开支不得被每个班次重复计入
- shift_flow 退款展示/合计口径、shift_audit、closed 快照汇率
- terminal reclaim 后 terminal-day 订单交叉校验
- CLOSING 班次必须阻塞 day-close
- F09 回收 stale CLOSING 不得在结账事务中途 commit
"""
from datetime import datetime, timedelta
import json

from sqlmodel import select

from app.models import (
    CashRegisterSession,
    Expense,
    Order,
    OrderItem,
    OrderRefundLine,
    OrderRefundRecord,
    Product,
    _VENEZUELA_TZ,
)
from app.services import shifts
from app.services.daily_settlement import order_totals_for_terminal_day
from app.services.shift_audit import build_shift_audit
from app.services.shift_flow import build_shift_flow
from app.services.shift_summary import compute_period_summary


def _now_ve():
    return datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)


def _ts(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _open_shift_row(
    session,
    *,
    opened=None,
    float_usd=0.0,
    float_bs=0.0,
    operator="test_bot",
    terminal_id="",
):
    opened = opened or _now_ve()
    shift = CashRegisterSession(
        opened_at=_ts(opened),
        closed_at=None,
        status="OPEN",
        opened_by=operator,
        operator=operator,
        bcv_rate_snapshot=100.0,
        opening_float_usd=float_usd,
        opening_float_bs=float_bs,
        terminal_id=terminal_id,
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift


def _closed_shift_row(session, *, opened, closed, snapshot=100.0, **overrides):
    shift = CashRegisterSession(
        opened_at=_ts(opened),
        closed_at=_ts(closed),
        status="CLOSED",
        opened_by="test_bot",
        operator="test_bot",
        closed_by="test_bot",
        bcv_rate_snapshot=snapshot,
        terminal_id="",
        **overrides,
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift


def _make_order(
    order_no,
    *,
    shift_id=None,
    total=100.0,
    base=None,
    tax=0.0,
    status="COMPLETED",
    payment_status="PAID",
    paid_at_sale=None,
    paid_amount=None,
    payment_method="Cash_USD",
    sale_mode="detal",
    created_at=None,
    bcv_rate=100.0,
    terminal_id="",
    payment_splits=None,
):
    if base is None:
        base = total - tax
    if paid_at_sale is None:
        paid_at_sale = total if payment_status == "PAID" else 0.0
    if paid_amount is None:
        paid_amount = paid_at_sale
    return Order(
        order_no=order_no,
        client_name="Cliente QA",
        operator="test_bot",
        base_amount_usd=base,
        tax_amount_usd=tax,
        igtf_amount_usd=0.0,
        total_usd=total,
        total_bs=total * bcv_rate,
        bcv_rate=bcv_rate,
        payment_method=payment_method,
        payment_splits=payment_splits,
        status=status,
        payment_status=payment_status,
        paid_at_sale_usd=paid_at_sale,
        paid_amount_usd=paid_amount,
        sale_mode=sale_mode,
        created_at=created_at or _now_ve(),
        shift_id=shift_id,
        terminal_id=terminal_id,
        business_date=(created_at or _now_ve()).strftime("%Y-%m-%d"),
    )


def test_open_shift_closed_at_is_null_and_summary_not_truncated(client, session):
    """F01：开班不能自动写 closed_at；OPEN summary 不能被旧 closed_at 截断。"""
    now = _now_ve()
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 1.0, "opening_float_bs": 0.0},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["shift"]["closed_at"] is None
    shift_id = body["shift"]["id"]

    shift = session.get(CashRegisterSession, shift_id)
    assert shift.closed_at is None

    # 模拟旧数据：OPEN 的 closed_at 被历史默认值写成 opened_at。
    shift.opened_at = _ts(now - timedelta(minutes=30))
    shift.closed_at = shift.opened_at
    session.add(shift)
    session.commit()
    session.add(
        _make_order(
            "FIX-OPEN-1",
            shift_id=shift_id,
            total=100.0,
            created_at=now - timedelta(minutes=10),
        )
    )
    session.commit()

    # /summary 以前把 closed_at 当 end_ve，被截成 1 分钟窗口 → total_sales=0。
    data = client.get(f"/api/pos/shifts/{shift_id}/summary").json()
    assert data["summary"]["summary"]["total_sales_usd"] == 100.0

    # 直接调用也必须忽略 OPEN 的 end_ve。
    direct = shifts.build_shift_summary(
        session, shift, end_ve=shifts.parse_ve(shift.closed_at)
    )
    assert direct["summary"]["total_sales_usd"] == 100.0


def test_refunded_unpaid_order_has_no_ghost_channel_or_credit(session):
    """H2：REFUNDED+UNPAID 不能把 total 当成已收款进 other 渠道/信用额。"""
    now = _now_ve()
    shift = _open_shift_row(session, opened=now - timedelta(hours=1), float_usd=1.0)
    order = _make_order(
        "FIX-UNPAID-REF",
        shift_id=shift.id,
        total=11430.0,
        base=9853.46,
        tax=1576.54,
        status="REFUNDED",
        payment_status="UNPAID",
        paid_at_sale=0.0,
        paid_amount=0.0,
        payment_method="Pago_Mixto",
        sale_mode="mayor",
        payment_splits=json.dumps(
            {"cashUsd": 0.0, "cardPos": 0.0, "biopago": 0.0, "pagoMovil": 0.0, "cashBs": 0.0}
        ),
        created_at=now - timedelta(minutes=30),
    )
    session.add(order)
    session.flush()
    item = OrderItem(
        order_id=order.id,
        code="FIX-UNPAID-编码",
        name="Test item",
        quantity=1,
        price_usd=11430.0,
        subtotal_usd=11430.0,
        base_quantity=1,
        cost_price_usd=5000.0,
        tax_rate=0.16,
        base_subtotal_usd=9853.46,
        tax_subtotal_usd=1576.54,
    )
    session.add(item)
    session.flush()
    refund = OrderRefundRecord(
        order_id=order.id,
        refund_amount_usd=11430.0,
        returned_paid_usd=0.0,
        reversed_debt_usd=11430.0,
        shift_id=shift.id,
        refund_method="Cash_USD",
        created_by="test_bot",
        created_at=now - timedelta(minutes=5),
    )
    session.add(refund)
    session.flush()
    session.add(
        OrderRefundLine(
            refund_id=refund.id,
            order_item_id=item.id,
            code=item.code,
            name=item.name,
            quantity=1,
            base_quantity=1,
            amount_usd=11430.0,
        )
    )
    session.commit()

    out = compute_period_summary(
        session,
        start_ve=now - timedelta(hours=1),
        end_ve=now + timedelta(minutes=10),
        fallback_rate=100.0,
        expense_window="created_at",
        refund_mode="refund_records",
        shift_id=shift.id,
        opening_float_usd=1.0,
        opening_float_bs=0.0,
    )
    assert out["expected_cash_drawer"].get("other", 0.0) == 0.0
    assert out["summary"]["expected_total_usd"] == 1.0
    assert out["summary"]["total_sales_usd"] == 11430.0
    assert out["summary"]["total_refund_usd"] == 11430.0
    assert out["summary"]["total_net_sales_usd"] == 0.0
    # 已全额退款冲欠的毛利批发信用额为 0（旧代码会留 11430）。
    assert out["summary"]["total_wholesale_credit_usd"] == 0.0


def test_non_cash_refund_gets_shift_and_deduces_channel(client, session):
    """H3：Pago_Movil 退款挂 OPEN 班次，summary 能看到退款并冲渠道。"""
    product = Product(
        code="FIX-REFUND-PM",
        name="Test refund pago movil",
        brand="GENERAL",
        stock=1,
        price=100.0,
        cost_price=50.0,
        tax_rate=0.0,
    )
    session.add(product)
    session.commit()
    session.refresh(product)

    opened = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 0.0, "opening_float_bs": 0.0},
    )
    assert opened.status_code == 200, opened.text
    shift_id = opened.json()["shift"]["id"]

    order = _make_order(
        "FIX-REFUND-PM-1",
        shift_id=shift_id,
        total=100.0,
        base=100.0,
        tax=0.0,
        payment_method="Pago_Movil",
        created_at=_now_ve() - timedelta(minutes=1),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            part_id=product.id,
            code=product.code,
            name=product.name,
            quantity=1,
            price_usd=100.0,
            subtotal_usd=100.0,
            base_quantity=1,
            cost_price_usd=50.0,
            tax_rate=0.0,
            base_subtotal_usd=100.0,
            tax_subtotal_usd=0.0,
        )
    )
    session.commit()

    res = client.post(
        f"/api/pos/orders/{order.id}/refund",
        json={"refund_method": "Pago_Movil"},
    )
    assert res.status_code == 200, res.text

    record = session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.order_id == order.id)
    ).one()
    assert record.shift_id == shift_id
    assert record.refund_method == "Pago_Movil"

    summary = client.get(f"/api/pos/shifts/{shift_id}/summary").json()["summary"]
    assert summary["summary"]["total_refund_usd"] == 100.0
    assert summary["expected_cash_drawer"]["pagoMovil"] == 0.0


def test_null_shift_expense_not_counted_into_any_shift(session):
    """H4：shift_id=NULL 的公司账户支出不得按时间窗落进每个班次。"""
    now = _now_ve()
    s1 = _open_shift_row(session, opened=now - timedelta(hours=1))
    s2 = _open_shift_row(session, opened=now - timedelta(hours=1), operator="test_bot_2")
    # Expense.created_at 是 UTC naive：VE now + 4h。
    session.add(
        Expense(
            category="Alquiler",
            amount=25.0,
            currency="USD",
            exchange_rate=1.0,
            payment_method="Cash_USD",
            created_at=now + timedelta(hours=4),
            shift_id=None,
        )
    )
    session.commit()

    for shift in (s1, s2):
        out = compute_period_summary(
            session,
            start_ve=now - timedelta(hours=1),
            end_ve=now + timedelta(minutes=10),
            fallback_rate=100.0,
            expense_window="created_at",
            refund_mode="refund_records",
            shift_id=shift.id,
        )
        assert out["summary"]["total_expenses_usd"] == 0.0
        assert out["expected_cash_drawer"]["cashUsd"] == 0.0

    # 挂在本班的开支仍照常计入（只影响本班）。
    session.add(
        Expense(
            category="Varios",
            amount=5.0,
            currency="USD",
            exchange_rate=1.0,
            payment_method="Cash_USD",
            created_at=now + timedelta(hours=4),
            shift_id=s1.id,
        )
    )
    session.commit()
    out1 = compute_period_summary(
        session,
        start_ve=now - timedelta(hours=1),
        end_ve=now + timedelta(minutes=10),
        fallback_rate=100.0,
        expense_window="created_at",
        refund_mode="refund_records",
        shift_id=s1.id,
    )
    out2 = compute_period_summary(
        session,
        start_ve=now - timedelta(hours=1),
        end_ve=now + timedelta(minutes=10),
        fallback_rate=100.0,
        expense_window="created_at",
        refund_mode="refund_records",
        shift_id=s2.id,
    )
    assert out1["summary"]["total_expenses_usd"] == 5.0
    assert out2["summary"]["total_expenses_usd"] == 0.0


def test_shift_flow_refund_amount_and_cancelled_order(session):
    """shift_flow 的 DEVOLUCION 用 refund_amount_usd；CANCELLED 不算销售。"""
    now = _now_ve()
    shift = _closed_shift_row(session, opened=now - timedelta(hours=1), closed=now, snapshot=100.0)
    order = _make_order(
        "FIX-FLOW-REF",
        shift_id=shift.id,
        total=11430.0,
        base=9853.46,
        tax=1576.54,
        status="REFUNDED",
        payment_status="UNPAID",
        paid_at_sale=0.0,
        paid_amount=0.0,
        payment_method="Pago_Mixto",
        sale_mode="mayor",
        created_at=now - timedelta(minutes=30),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderRefundRecord(
            order_id=order.id,
            refund_amount_usd=11430.0,
            returned_paid_usd=0.0,
            reversed_debt_usd=11430.0,
            shift_id=shift.id,
            refund_method="Cash_USD",
            created_by="test_bot",
            created_at=now - timedelta(minutes=5),
        )
    )
    session.add(
        _make_order(
            "FIX-FLOW-CANCELLED",
            shift_id=shift.id,
            total=777.0,
            status="CANCELLED",
            payment_status="UNPAID",
            paid_at_sale=0.0,
            created_at=now - timedelta(minutes=20),
        )
    )
    session.commit()

    flow = build_shift_flow(session, shift)
    assert flow["totals"]["refunds_usd"] == 11430.0
    devol = [row for row in flow["rows"] if row["type"] == "DEVOLUCION"]
    assert len(devol) == 1
    assert devol[0]["usd"] == -11430.0
    assert flow["totals"]["sales_usd"] == 11430.0  # CANCELLED 777 未混入


def test_closed_shift_summary_uses_bcv_rate_snapshot(session):
    """CLOSED 重算不能拿今天的汇率回算；必须用 bcv_rate_snapshot。"""
    now = _now_ve()
    shift = _closed_shift_row(
        session,
        opened=now - timedelta(hours=1),
        closed=now,
        snapshot=123.45,
        opening_float_bs=123.45,
    )
    out = shifts.build_shift_summary(session, shift)
    assert out["bcv_rate"] == 123.45
    assert out["summary"]["expected_drawer_usd"] == 1.0


def test_shift_audit_revenue_check_compares_gross_sales(session):
    """shift_audit 的 revenue_mismatch 必须比较 total_sales，不是净现金流。"""
    now = _now_ve()
    shift = _closed_shift_row(
        session,
        opened=now - timedelta(hours=1),
        closed=now,
        snapshot=100.0,
        total_revenue_usd=100.0,
    )
    order = _make_order(
        "FIX-AUDIT-REF",
        shift_id=shift.id,
        total=100.0,
        base=100.0,
        payment_status="PAID",
        paid_at_sale=100.0,
        payment_method="Cash_USD",
        created_at=now - timedelta(minutes=30),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderRefundRecord(
            order_id=order.id,
            refund_amount_usd=100.0,
            returned_paid_usd=100.0,
            reversed_debt_usd=0.0,
            shift_id=shift.id,
            refund_method="Cash_USD",
            created_by="test_bot",
            created_at=now - timedelta(minutes=5),
        )
    )
    session.commit()
    audit = build_shift_audit(session, shift)
    codes = [check["code"] for check in audit["checks"]]
    assert "revenue_mismatch" not in codes, codes
    assert audit["recomputed"]["total_sales_usd"] == 100.0
    assert audit["recomputed"]["net_cash_flow_usd"] == 0.0


def test_open_shift_audit_has_no_false_channel_mismatch(client, session):
    """OPEN 班次 system_* 还没写，不能报 channel_mismatch。"""
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 5.0, "opening_float_bs": 0.0},
    )
    assert res.status_code == 200, res.text
    shift_id = res.json()["shift"]["id"]
    body = client.get(f"/api/pos/shifts/{shift_id}/audit").json()
    assert "channel_mismatch" not in [c["code"] for c in body["checks"]]
    cash = next(row for row in body["channels"] if row["key"] == "cashUsd")
    assert cash["recomputed"] == 5.0
    assert cash["booked"] == 0.0


def test_terminal_reclaim_order_totals_follow_shift_terminal(session):
    """reclaim 之后 terminal-day 的订单交叉校验要跟随班次的新 terminal。"""
    today = _now_ve().strftime("%Y-%m-%d")
    shift = _open_shift_row(session)
    shift.terminal_id = "CAJA-A"
    session.add(shift)
    session.commit()

    order = _make_order(
        "FIX-RECLAIM-1",
        shift_id=shift.id,
        total=237.4,
        terminal_id="CAJA-A",
        created_at=_now_ve() - timedelta(minutes=1),
    )
    order.business_date = today
    session.add(order)
    session.commit()

    shifts.reclaim_shift_terminal(
        session,
        shift,
        terminal_id="CAJA-B",
        terminal_label="Caja B",
        actor_name="test_bot",
        actor_role="super_admin",
    )
    session.commit()

    assert order_totals_for_terminal_day(session, today, "CAJA-B") == {
        "order_count": 1,
        "total_usd": 237.4,
    }
    assert order_totals_for_terminal_day(session, today, "CAJA-A") == {
        "order_count": 0,
        "total_usd": 0.0,
    }


def test_day_close_blocks_closing_shift(client, session):
    """CLOSING 的班次必须阻塞 day-close，不能被当“已关”漏进 ACTA。"""
    day = "2026-12-09"
    session.add(
        CashRegisterSession(
            opened_at=f"{day} 08:00:00",
            closed_at=f"{day} 09:00:00",
            status="CLOSED",
            opened_by="test_bot",
            operator="test_bot",
            closed_by="test_bot",
            bcv_rate_snapshot=1.0,
            system_cash_usd=10.0,
            actual_cash_usd=10.0,
            total_revenue_usd=10.0,
        )
    )
    session.add(
        CashRegisterSession(
            opened_at=f"{day} 10:00:00",
            closed_at=f"{day} 11:00:00",
            status="CLOSING",
            opened_by="test_bot",
            operator="test_bot",
            bcv_rate_snapshot=1.0,
            total_revenue_usd=50.0,
            system_cash_usd=50.0,
        )
    )
    session.commit()

    payload = client.get(f"/api/pos/day-close?date={day}").json()
    assert payload["open_shift_count"] == 1
    assert payload["can_close"] is False
    blocked = client.post(f"/api/pos/day-close?date={day}")
    assert blocked.status_code == 409, blocked.text


def test_release_stale_closing_does_not_commit_checkout_state(session):
    """F09：release_stale_closing 在结账事务中途不能 commit 已扣的库存/流水。"""
    now = _now_ve()
    stale = CashRegisterSession(
        opened_at=_ts(now - timedelta(hours=1)),
        closed_at=_ts(now - timedelta(minutes=5)),
        status="CLOSING",
        opened_by="test_bot",
        operator="test_bot",
        bcv_rate_snapshot=100.0,
        terminal_id="",
    )
    session.add(stale)
    session.commit()
    stale_id = stale.id

    # 模拟 checkout 在 prepare_order_items 之后、require_open_shift 之前的
    # 同一事务里已经写入的库存/流水（这里用一条 Expense 代表 pending 写入）。
    pending = Expense(
        category="StaleLeak",
        amount=10.0,
        created_at=now + timedelta(hours=4),
        shift_id=None,
    )
    session.add(pending)
    session.flush()

    released = shifts.release_stale_closing(session, "test_bot")
    assert released == 1
    assert session.get(CashRegisterSession, stale_id).status == "OPEN"

    # 没有 commit：后续任何异常 rollback 必须把 pending 写入一起回滚。
    session.rollback()
    assert session.exec(
        select(Expense).where(Expense.category == "StaleLeak")
    ).first() is None
    after = session.get(CashRegisterSession, stale_id)
    assert after.status == "CLOSING"

    # 正常路径：调用方最后自己 commit 才落库。
    assert shifts.release_stale_closing(session, "test_bot") == 1
    session.commit()
    session.refresh(after)
    assert after.status == "OPEN"
    assert after.closed_at is None
