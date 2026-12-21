"""收银台每日收款流水（/api/pos/daily-flow）与班次小计归属对齐测试。"""

import json
from datetime import datetime, timedelta

from sqlmodel import Session

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    CashRegisterSession,
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Expense,
    Order,
    OrderItem,
    OrderRefundRecord,
    QuotationRecord,
    _VENEZUELA_TZ,
)
from app.services.daily_flow import build_daily_flow
from app.services.shifts import build_scope_summary


def _make_order(
    session: Session,
    order_no: str,
    *,
    day: datetime,
    operator: str = "cajero1",
    sales_channel: str = "detal",
    sale_mode: str = "detal",
    document_kind: str = "QUOTE",
    base: float = 100.0,
    iva: float = 0.0,
    igtf: float = 0.0,
    paid: float | None = None,
    payment_method: str = "Cash_USD",
    status: str = "COMPLETED",
    payment_status: str = "PAID",
    shift_id: int | None = None,
) -> Order:
    total = base + iva + igtf
    paid_val = total if paid is None else paid
    order = Order(
        order_no=order_no,
        client_name="Cliente QA",
        operator=operator,
        sales_channel=sales_channel,
        sale_mode=sale_mode,
        document_kind=document_kind,
        base_amount_usd=base,
        tax_amount_usd=iva,
        igtf_amount_usd=igtf,
        total_usd=total,
        total_bs=total * 10.0,
        bcv_rate=10.0,
        paid_at_sale_usd=paid_val,
        paid_amount_usd=paid_val,
        payment_method=payment_method,
        status=status,
        payment_status=payment_status,
        shift_id=shift_id,
        created_at=day,
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            oem=f"SKU-{order_no}",
            name=f"Producto {order_no}",
            quantity=1,
            price_usd=base + iva,
            subtotal_usd=base + iva,
            base_subtotal_usd=base,
            tax_subtotal_usd=iva,
            cost_price_usd=40.0,
            tax_rate=0.16 if iva > 0 else 0.0,
        )
    )
    return order


def test_daily_flow_one_way_fiscal_visibility_and_dual_totals(session: Session):
    day_dt = datetime(2026, 12, 15, 11, 0)
    target = day_dt.date()

    # 1. Facturación 税控发票（含 IVA + IGTF）
    _make_order(
        session,
        "FAC-001",
        day=day_dt,
        sales_channel="fiscal",
        sale_mode="detal",
        document_kind="FISCAL_INVOICE",
        base=100.0,
        iva=16.0,
        igtf=3.0,
    )
    # 2. 零售报价单（Detal）
    _make_order(
        session,
        "DET-001",
        day=day_dt + timedelta(minutes=10),
        sales_channel="detal",
        sale_mode="detal",
        document_kind="QUOTE",
        base=50.0,
    )
    # 3. 批发报价单（Mayor，部分赊销）
    _make_order(
        session,
        "MAY-001",
        day=day_dt + timedelta(minutes=20),
        sales_channel="mayor",
        sale_mode="mayor",
        document_kind="QUOTE",
        base=200.0,
        paid=80.0,
        payment_status="PARTIAL",
    )
    # 4. 客户回款（UTC 时间）
    cli = Client(name="Cliente Mayor", debt=0.0)
    session.add(cli)
    session.flush()
    session.add(
        ClientPaymentRecord(
            client_id=cli.id,
            client_name=cli.name,
            amount_usd=30.0,
            original_currency="USD",
            original_amount=30.0,
            bcv_rate=10.0,
            payment_method="Cash_USD",
            operator="cajero1",
            timestamp=day_dt + timedelta(hours=4, minutes=30),
        )
    )
    # 5. 当日支出（UTC 时间）
    session.add(
        Expense(
            category="Operación",
            description="Bolsa",
            amount=10.0,
            currency="USD",
            exchange_rate=10.0,
            payment_method="Cash_USD",
            created_by="cajero1",
            expense_date=target.isoformat(),
            created_at=day_dt + timedelta(hours=4, minutes=40),
        )
    )
    session.commit()

    # 6. Mayor Cotizar 生成的报价单（UTC 时间）
    session.add(
        QuotationRecord(
            quotation_no="COT-001",
            client_name="Cliente Mayor",
            operator="cajero1",
            total_usd=40.0,
            total_bs=400.0,
            bcv_rate=10.0,
            lang="es",
            items_json=json.dumps(
                [{"oem": "A1", "name": "Artículo", "quantity": 2, "price": 20, "subtotal": 40}]
            ),
            timestamp=day_dt + timedelta(hours=4, minutes=50),
        )
    )
    session.commit()

    # 全店维度（含 Facturación 只读）
    all_flow = build_daily_flow(session, target_date=target, scope="all", can_view_all=True)
    assert all_flow["summary"]["gross_total_usd"] == 369.0  # 119 + 50 + 200
    assert all_flow["summary"]["gross_base_usd"] == 350.0   # 100 + 50 + 200
    assert all_flow["summary"]["iva_usd"] == 16.0
    assert all_flow["summary"]["igtf_usd"] == 3.0
    assert all_flow["summary"]["repaid_usd"] == 30.0
    assert "expenses_usd" not in all_flow["summary"]
    assert "expenses" not in all_flow
    assert all(row["type"] != "EXPENSE" for row in all_flow["timeline"])
    assert all_flow["summary"]["wholesale_credit_usd"] == 120.0
    assert all_flow["summary"]["collected_usd"] == 279.0    # 119 + 50 + 80 + 30
    # 渠道合计必须与 Cobro real 一致，不再被开支扣减。
    channels_total_usd = sum(c["amount_usd"] for c in all_flow["channels"])
    assert round(channels_total_usd, 2) == all_flow["summary"]["collected_usd"]
    assert len(all_flow["orders"]) == 3
    assert any(o["is_fiscal_readonly"] for o in all_flow["orders"])

    # 报价单只单独展示，不进入销售、票数、渠道和收款合计。
    assert all_flow["summary"]["quotes_count"] == 1
    assert len(all_flow["quotes"]) == 1
    quote = all_flow["quotes"][0]
    assert quote["quotation_no"] == "COT-001"
    assert quote["total_usd"] == 40.0
    assert quote["status"] == "QUOTE"
    assert quote["items_count"] == 1
    assert all_flow["summary"]["gross_total_usd"] == 369.0
    assert all_flow["summary"]["collected_usd"] == 279.0

    # 仅 Presupuestos 维度：不包含 Facturación，但包含 Mayor 报价单
    pres_flow = build_daily_flow(session, target_date=target, scope="presupuesto", can_view_all=True)
    assert pres_flow["summary"]["gross_total_usd"] == 250.0
    assert len(pres_flow["orders"]) == 2
    assert all(not o["is_fiscal_readonly"] for o in pres_flow["orders"])
    assert [q["quotation_no"] for q in pres_flow["quotes"]] == ["COT-001"]

    # Mayor 维度同样能看到报价单，Detal 维度看不到
    mayor_flow = build_daily_flow(session, target_date=target, scope="mayor", can_view_all=True)
    assert [q["quotation_no"] for q in mayor_flow["quotes"]] == ["COT-001"]
    detal_flow = build_daily_flow(session, target_date=target, scope="detal", can_view_all=True)
    assert detal_flow["quotes"] == []
    assert detal_flow["summary"]["quotes_count"] == 0

    # 仅 Facturación 维度
    fiscal_flow = build_daily_flow(session, target_date=target, scope="fiscal", can_view_all=True)
    assert fiscal_flow["summary"]["gross_total_usd"] == 119.0
    assert fiscal_flow["summary"]["gross_base_usd"] == 100.0
    assert len(fiscal_flow["orders"]) == 1
    assert fiscal_flow["orders"][0]["is_fiscal_readonly"] is True
    assert fiscal_flow["quotes"] == []


def test_daily_flow_endpoint_scopes_cashier_to_self(client, session: Session):
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    day_str = now_ve.strftime("%Y-%m-%d")
    _make_order(session, "OP-1", day=now_ve, operator="ana", base=40.0)
    _make_order(session, "OP-2", day=now_ve, operator="luis", base=60.0)
    session.commit()

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="ana", role="cashier", permissions=["pos:checkout"]
    )
    res = client.get(f"/api/pos/daily-flow?date={day_str}&scope=all")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["can_view_all"] is False
    assert data["summary"]["gross_total_usd"] == 40.0
    assert len(data["orders"]) == 1
    assert data["orders"][0]["operator"] == "ana"


def test_build_scope_summary_matches_shift_summary_unbound_rules(session: Session):
    start_ve = datetime(2026, 12, 16, 8, 0)
    shift = CashRegisterSession(
        opened_at=start_ve.strftime("%Y-%m-%d %H:%M:%S"),
        status="OPEN",
        opened_by="ana",
        operator="ana",
    )
    session.add(shift)
    session.flush()

    order = _make_order(session, "SC-1", day=start_ve + timedelta(minutes=5), operator="ana", shift_id=shift.id, base=100.0)
    # 未绑定班次的退款：不应被计入任何班次
    session.add(
        OrderRefundRecord(
            order_id=order.id,
            refund_amount_usd=50.0,
            returned_paid_usd=50.0,
            reversed_debt_usd=0.0,
            shift_id=None,
            created_by="ana",
            created_at=start_ve + timedelta(minutes=10),
        )
    )
    # 其他操作员的未绑定回款：不应计入 ana 的班次
    cli = Client(name="Otro", debt=0.0)
    session.add(cli)
    session.flush()
    session.add(
        ClientPaymentRecord(
            client_id=cli.id,
            client_name=cli.name,
            amount_usd=25.0,
            payment_method="Cash_USD",
            operator="luis",
            shift_id=None,
            timestamp=start_ve + timedelta(hours=4, minutes=15),
        )
    )
    session.commit()

    rows = build_scope_summary(session, shift, end_ve=start_ve + timedelta(hours=2))
    total_row = next(r for r in rows if r["key"] == "total")
    assert total_row["refunds_usd"] == 0.0
    assert total_row["collected_usd"] == 100.0


def test_daily_flow_cross_scope_repayment_prorates_selected_scope(session: Session):
    day_dt = datetime(2026, 12, 17, 10, 0)
    fiscal = _make_order(
        session, "FAC-R1", day=day_dt, sales_channel="fiscal",
        document_kind="FISCAL_INVOICE", base=100.0,
    )
    detal = _make_order(session, "DET-R1", day=day_dt, base=50.0)
    cli = Client(name="Cliente Mixto", debt=0.0)
    session.add(cli)
    session.flush()
    pay = ClientPaymentRecord(
        client_id=cli.id, client_name=cli.name, amount_usd=100.0,
        original_currency="USD", original_amount=100.0, bcv_rate=10.0,
        payment_method="Cash_USD", operator="cajero1",
        timestamp=day_dt + timedelta(hours=5),
    )
    session.add(pay)
    session.flush()
    session.add(ClientPaymentAllocation(
        payment_id=pay.id, order_id=fiscal.id, amount_usd=60.0,
        effective_date=day_dt.date(),
    ))
    session.add(ClientPaymentAllocation(
        payment_id=pay.id, order_id=detal.id, amount_usd=40.0,
        effective_date=day_dt.date(),
    ))
    session.commit()

    detal_flow = build_daily_flow(session, target_date=day_dt.date(), scope="detal", can_view_all=True)
    assert detal_flow["summary"]["repaid_usd"] == 40.0
    assert len(detal_flow["repayments"]) == 1
    assert detal_flow["repayments"][0]["amount_usd"] == 40.0
    cash = next(c for c in detal_flow["channels"] if c["key"] == "cashUsd")
    assert cash["amount"] == 90.0  # 50 当单实收 + 40 回款核销到 Detal

    all_flow = build_daily_flow(session, target_date=day_dt.date(), scope="all", can_view_all=True)
    assert all_flow["summary"]["repaid_usd"] == 100.0


def test_daily_flow_avg_ticket_uses_net_after_full_refund(session: Session):
    day_dt = datetime(2026, 12, 18, 10, 0)
    _make_order(session, "OK-1", day=day_dt, base=50.0)
    refunded = _make_order(
        session, "REF-1", day=day_dt + timedelta(minutes=5),
        base=100.0, status="REFUNDED",
    )
    session.add(OrderRefundRecord(
        order_id=refunded.id, refund_amount_usd=100.0, returned_paid_usd=100.0,
        reversed_debt_usd=0.0, created_by="cajero1",
        created_at=day_dt + timedelta(minutes=10),
    ))
    session.commit()
    flow = build_daily_flow(session, target_date=day_dt.date(), scope="all", can_view_all=True)
    assert flow["summary"]["gross_total_usd"] == 150.0
    assert flow["summary"]["refunds_total_usd"] == 100.0
    assert flow["summary"]["tickets"] == 1
    assert flow["summary"]["avg_ticket_total_usd"] == 50.0
    assert flow["summary"]["avg_ticket_base_usd"] == 50.0


def test_daily_flow_cashier_with_shift_manage_cannot_view_store(session: Session, client):
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    day_str = now_ve.strftime("%Y-%m-%d")
    _make_order(session, "OWN-1", day=now_ve, operator="ana", base=40.0)
    _make_order(session, "OTHER-1", day=now_ve, operator="luis", base=60.0)
    session.commit()
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="ana", role="cashier", permissions=["pos:checkout", "shift:manage"]
    )
    res = client.get(f"/api/pos/daily-flow?date={day_str}&scope=all&operator=luis")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["can_view_all"] is False
    assert data["summary"]["gross_total_usd"] == 40.0
    assert [o["operator"] for o in data["orders"]] == ["ana"]
    assert data["operators"] == ["ana"]


def test_daily_flow_search_spans_all_dates(session: Session):
    old_day = datetime(2026, 12, 14, 16, 39)
    _make_order(
        session,
        "M-00001",
        day=old_day,
        sales_channel="mayor",
        sale_mode="mayor",
        base=200.0,
    )
    session.add(
        QuotationRecord(
            quotation_no="QT-OLD-1",
            client_name="Cliente Histórico",
            operator="admin",
            total_usd=75.0,
            total_bs=750.0,
            bcv_rate=10.0,
            lang="es",
            items_json=json.dumps(
                [{"oem": "B2", "name": "Artículo", "quantity": 3, "price": 25, "subtotal": 75}]
            ),
            timestamp=old_day + timedelta(hours=4),
        )
    )
    session.commit()

    target = old_day.date() + timedelta(days=7)
    day_flow = build_daily_flow(session, target_date=target, can_view_all=True)
    assert day_flow["orders"] == []
    assert day_flow["quotes"] == []
    assert day_flow["search_all_dates"] is False

    by_order = build_daily_flow(
        session, target_date=target, q="M-00001", can_view_all=True
    )
    assert by_order["search_all_dates"] is True
    assert by_order["scope_subtotals"] == []
    assert [o["order_no"] for o in by_order["orders"]] == ["M-00001"]
    assert by_order["summary"]["gross_total_usd"] == 200.0
    assert by_order["orders"][0]["created_at"].startswith("2026-12-14")

    by_quote = build_daily_flow(
        session, target_date=target, q="QT-OLD-1", can_view_all=True
    )
    assert by_quote["search_all_dates"] is True
    assert [q["quotation_no"] for q in by_quote["quotes"]] == ["QT-OLD-1"]
