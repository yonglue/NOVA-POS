"""日结对账 (daily-close) 的资金计算测试。

覆盖 `total_sales_usd` / `total_refund_usd` / `net_cash_flow_usd` 三个
"错了就是对账对不上"的核心数字。

注意：本接口内部用同一份 date 范围去比较 Order.created_at（VE naive）
和 ClientPaymentRecord.timestamp（UTC），存在口径混用（已知问题）。
这里只锁当前行为，不修口径。
"""
from datetime import datetime, timedelta

from sqlmodel import Session

from app.models import (
    AutoPart,
    Client,
    ClientPaymentRecord,
    Expense,
    Order,
    OrderItem,
    _VENEZUELA_TZ,
)


import pytest
from decimal import Decimal
from types import SimpleNamespace


@pytest.fixture(autouse=True)
def _stub_effective_rate(monkeypatch):
    """daily-close 内部依赖 get_effective_rate 作兜底；测试用固定值避免网络/DB。"""
    monkeypatch.setattr(
        "app.routers.reports.get_effective_rate",
        lambda: SimpleNamespace(rate=Decimal("36.5")),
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
    """退款：total_refund 上升、net_cash_flow 下降、原渠道扣减。"""
    _order_at_today_ve(session, "DC-S", 100.0, "Cash_USD", status="COMPLETED")
    _order_at_today_ve(session, "DC-R", 40.0, "Cash_USD", status="REFUNDED")
    session.commit()

    date = _today_ve()
    res = client.get(f"/api/reports/daily-close?date={date}")
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["summary"]["total_sales_usd"] == 100.0
    assert data["summary"]["total_refund_usd"] == 40.0
    # 净现金 = 100 - 40 = 60
    assert data["summary"]["net_cash_flow_usd"] == 60.0
    # 现金箱 = 100 - 40 = 60
    assert data["expected_cash_drawer"]["cashUsd"] == 60.0


def test_daily_close_expense_reduces_net(client, session: Session):
    """开支：net_cash_flow 扣减，other 渠道记负。"""
    _order_at_today_ve(session, "DC-EXP-S", 100.0, "Cash_USD")
    # Expense.created_at 是 UTC naive，显式构造"落在 VE 今天的 UTC 时刻"，
    # 不依赖运行机器的时区（避免 CI=UTC 才碰巧通过的情况）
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
