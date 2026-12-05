"""日结对账 (daily-close) 的资金计算测试。

覆盖 `total_sales_usd` / `total_refund_usd` / `net_cash_flow_usd` 三个
"错了就是对账对不上"的核心数字。

口径说明（2026-11-08 修复后）：
- total_sales_usd: 毛销售额，含所有 status != 'CANCELLED' 的订单（含 REFUNDED）
- total_refund_usd: 退款总额，单独计负项
- net_cash_flow_usd = sales - refund + repaid - expenses
- 该口径修复了"卖了再退时现金箱被扣两次"的 bug
  （详见 test_daily_close_sold_then_refunded_cash_not_double_deducted）
- 时间口径：Expense 按 VE 业务日期 expense_date 查询，Order.created_at 是 VE naive，
  ClientPaymentRecord.timestamp 是 UTC naive 并换算查询边界。
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlmodel import Session

from app.models import (
    Product,
    Client,
    ClientPaymentRecord,
    Expense,
    Order,
    OrderItem,
    OrderRefundRecord,
    _VENEZUELA_TZ,
)
from app.services.shift_summary import compute_period_summary


import pytest
from decimal import Decimal
from types import SimpleNamespace


@pytest.fixture(autouse=True)
def _stub_effective_rate(monkeypatch):
    """daily-close 内部依赖 get_effective_rate 作兜底；测试用固定值避免网络/DB。"""
    monkeypatch.setattr(
        "app.routers.reports.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("36.5")),
    )


def _today_ve() -> str:
    """接口按 VE 时区理解 date 参数（因为 Order.created_at 是 VE naive）。"""
    return datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d")


def _utc_dt_for_ve_date(date_str: str, hour_utc: int = 12) -> datetime:
    """给定 VE 日期，构造落在「该 VE 日 UTC 范围内」的时间戳。

    VE 日期 D 对应 UTC 时间范围 [D 04:00, D+1 04:00)。
    默认取中间（D 12:00 UTC），避开边界。
    """
    d = datetime.strptime(date_str, "%Y-%m-%d")
    return d + timedelta(hours=hour_utc)


def _order_at_today_ve(session, no, total_usd, payment_method, status="COMPLETED"):
    """造一张「今天（VE）」的订单。"""
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    o = Order(
        order_no=no,
        client_name="C",
        operator="U",
        payment_method=payment_method,
        total_usd=total_usd,
        total_bs=total_usd * 36.5,
        bcv_rate=36.5,
        base_amount_usd=total_usd,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        status=status,
        payment_status="PAID",
        created_at=now_ve,
    )
    session.add(o)
    session.flush()
    return o


def test_daily_close_sums_sales_by_channel(client, session: Session):
    """正向销售：现金 + Zelle 各自进对应渠道，总额正确。"""
    _order_at_today_ve(session, "DC-1", 50.0, "Cash_USD")
    _order_at_today_ve(session, "DC-2", 30.0, "Zelle")
    session.commit()

    date = _today_ve()
    res = client.get(f"/api/reports/daily-close?date={date}")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["summary"]["total_sales_usd"] == 80.0
    assert data["summary"]["total_refund_usd"] == 0.0
    # 现金箱渠道：Cash_USD=50、Zelle=30
    assert data["expected_cash_drawer"]["cashUsd"] == 50.0
    assert data["expected_cash_drawer"]["zelle"] == 30.0


def test_daily_close_refund_reduces_net_and_channel(client, session: Session):
    """退款：total_refund 上升、net_cash_flow 下降、原渠道扣减。

    毛额法口径：sales 含所有非 CANCELLED 订单（含 REFUNDED）。
    修复前用"凭空 REFUNDED 单"锁净额法，导致真实"卖了再退"场景现金箱被扣两次。
    """
    _order_at_today_ve(session, "DC-S", 100.0, "Cash_USD", status="COMPLETED")
    _order_at_today_ve(session, "DC-R", 40.0, "Cash_USD", status="REFUNDED")
    session.commit()

    date = _today_ve()
    res = client.get(f"/api/reports/daily-close?date={date}")
    assert res.status_code == 200, res.text
    data = res.json()

    # 毛额法：sales = 100（真实卖出）+ 40（退款单曾卖出过）= 140
    assert data["summary"]["total_sales_usd"] == 140.0
    assert data["summary"]["total_refund_usd"] == 40.0
    # 净现金 = 140 - 40 = 100
    assert data["summary"]["net_cash_flow_usd"] == 100.0
    # 现金箱 = (100 + 40) - 40 = 100
    assert data["expected_cash_drawer"]["cashUsd"] == 100.0


def test_daily_close_sold_then_refunded_cash_not_double_deducted(client, session: Session):
    """核心 bug 回归：同一订单"卖了再退"，现金箱只应扣一次（而非两次）。

    真实业务路径：先 COMPLETED 卖出 30，再变 REFUNDED。
    修复前：sales 段 -30（订单移出）+ refund 段 -30 = cashUsd 净变化 -60（错）。
    修复后：sales 段保留 +30、refund 段 -30 = cashUsd 净变化 -30（正确）。
    """
    from app.models import Order

    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    o = Order(
        order_no="DC-SOLD-REFUND",
        client_name="C",
        operator="U",
        payment_method="Cash_USD",
        total_usd=30.0,
        total_bs=30.0 * 36.5,
        bcv_rate=36.5,
        base_amount_usd=30.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        status="COMPLETED",
        payment_status="PAID",
        created_at=now_ve,
    )
    session.add(o); session.commit(); session.refresh(o)

    date = _today_ve()
    res = client.get(f"/api/reports/daily-close?date={date}")
    cash_before = res.json()["expected_cash_drawer"]["cashUsd"]
    assert cash_before == 30.0, f"退款前 cashUsd 应 30，实际 {cash_before}"

    o.status = "REFUNDED"
    session.add(o); session.commit()

    res = client.get(f"/api/reports/daily-close?date={date}")
    data = res.json()
    cash_after = data["expected_cash_drawer"]["cashUsd"]
    assert cash_after == 0.0, (
        f"退款后 cashUsd 应 0（净变化 -30），实际 {cash_after}。"
        f"若为 -30 说明双重扣减 bug 未修复。"
    )
    assert data["summary"]["total_sales_usd"] == 30.0
    assert data["summary"]["total_refund_usd"] == 30.0
    assert data["summary"]["net_cash_flow_usd"] == 0.0


def test_daily_close_expense_reduces_net(client, session: Session):
    """开支：net_cash_flow 扣减，other 渠道记负。"""
    _order_at_today_ve(session, "DC-EXP-S", 100.0, "Cash_USD")
    # 显式提供 VE 业务日期，不依赖运行机器的时区。
    date_str = _today_ve()
    utc_ts = _utc_dt_for_ve_date(date_str, hour_utc=12)
    e = Expense(
        category="Test",
        amount=25.0,
        currency="USD",
        exchange_rate=1.0,
        payment_method="Cash_USD",
        created_at=utc_ts,
        expense_date=date_str,
    )
    session.add(e)
    session.commit()

    date = _today_ve()
    res = client.get(f"/api/reports/daily-close?date={date}")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["summary"]["total_expenses_usd"] == 25.0
    assert data["summary"]["net_cash_flow_usd"] == 75.0


def test_daily_close_expense_uses_business_date_over_utc_created_at(
    client, session: Session
):
    expense_date = "2026-11-12"
    session.add(
        Expense(
            category="Test",
            amount=25.0,
            currency="USD",
            exchange_rate=1.0,
            payment_method="Cash_USD",
            created_at=datetime(2026, 11, 13, 5, 0),
            expense_date=expense_date,
        )
    )
    session.commit()

    same_day = client.get(f"/api/reports/daily-close?date={expense_date}")
    next_day = client.get("/api/reports/daily-close?date=2026-11-13")

    assert same_day.status_code == 200, same_day.text
    assert next_day.status_code == 200, next_day.text
    assert same_day.json()["summary"]["total_expenses_usd"] == 25.0
    assert next_day.json()["summary"]["total_expenses_usd"] == 0.0


def test_daily_close_includes_expense_created_at_2300_in_caracas(
    client, session: Session
):
    local_created_at = datetime(
        2026, 11, 12, 23, 0, tzinfo=ZoneInfo("America/Caracas")
    )
    created_at_utc = local_created_at.astimezone(timezone.utc).replace(tzinfo=None)
    session.add(
        Expense(
            category="Test",
            amount=7.0,
            currency="USD",
            exchange_rate=1.0,
            payment_method="Cash_USD",
            created_at=created_at_utc,
            expense_date=local_created_at.strftime("%Y-%m-%d"),
        )
    )
    session.commit()

    same_day = client.get("/api/reports/daily-close?date=2026-11-12")
    next_day = client.get("/api/reports/daily-close?date=2026-11-13")

    assert same_day.status_code == 200, same_day.text
    assert next_day.status_code == 200, next_day.text
    assert same_day.json()["summary"]["total_expenses_usd"] == 7.0
    assert next_day.json()["summary"]["total_expenses_usd"] == 0.0


def test_refund_record_channel_overrides_original_order_channel(session: Session):
    """实际退款渠道优先：现金销售退到 Pago Móvil 时，不应再扣现金箱。"""
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    order = Order(
        order_no="DC-REFUND-CHANNEL",
        client_name="C",
        operator="U",
        payment_method="Cash_USD",
        total_usd=100.0,
        total_bs=3650.0,
        bcv_rate=36.5,
        base_amount_usd=100.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        status="REFUNDED",
        payment_status="PAID",
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
        created_at=now_ve,
    )
    session.add(order)
    session.flush()
    session.add(OrderRefundRecord(
        order_id=order.id,
        client_id=None,
        refund_amount_usd=100.0,
        returned_paid_usd=100.0,
        reversed_debt_usd=0.0,
        refund_method="Pago_Movil",
        refund_reference="PM-1",
        refund_bcv_rate=36.5,
        created_by="U",
        created_at=now_ve,
    ))
    session.commit()

    summary = compute_period_summary(
        session,
        start_ve=now_ve - timedelta(hours=1),
        end_ve=now_ve + timedelta(hours=1),
        fallback_rate=36.5,
        refund_mode="refund_records",
    )
    channels = summary["expected_cash_drawer"]
    assert channels["cashUsd"] == 100.0
    assert channels["pagoMovil"] == -3650.0


def test_shift_summary_ignores_unbound_refund(session: Session):
    """未绑定班次的退款不能兜底算进任何开班，否则会重复扣现金。"""
    from app.models import CashRegisterSession
    from app.services.shifts import build_shift_summary

    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    order = _order_at_today_ve(session, "DC-NULL-REF", 100.0, "Cash_USD")
    session.add(
        OrderRefundRecord(
            order_id=order.id,
            client_id=None,
            refund_amount_usd=100.0,
            returned_paid_usd=100.0,
            reversed_debt_usd=0.0,
            refund_method="Cash_USD",
            refund_bcv_rate=36.5,
            created_by="U",
            shift_id=None,
            created_at=now_ve,
        )
    )
    shift = CashRegisterSession(
        opened_at=(now_ve - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
        status="OPEN",
        opened_by="U",
        operator="U",
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)

    summary = build_shift_summary(session, shift)
    assert summary["summary"]["total_refund_usd"] == 0.0
    assert summary["expected_cash_drawer"]["cashUsd"] == 100.0
