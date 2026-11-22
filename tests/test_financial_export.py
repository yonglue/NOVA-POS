from datetime import datetime

from openpyxl import load_workbook

from app.models import Client, Expense, Order, OrderItem, PayrollCost, PayrollPeriod


def _seed_financial(session):
    client = Client(name="Finance Debt", client_code="FIN-DEBT", debt=20)
    session.add(client)
    session.flush()

    order = Order(
        order_no="FIN-001",
        client_id=client.id,
        client_name=client.name,
        operator="test",
        base_amount_usd=100,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=100,
        total_bs=90000,
        bcv_rate=900,
        payment_method="CASH_USD",
        status="COMPLETED",
        created_at=datetime(2026, 2, 10, 12, 0),
    )
    session.add(order)
    session.flush()
    session.add(OrderItem(
        order_id=order.id,
        oem="FIN-OEM",
        name="Finance item",
        quantity=2,
        price_usd=50,
        subtotal_usd=100,
        cost_price_usd=20,
    ))
    session.add(Expense(
        category="TEST",
        description="finance export test",
        amount=10,
        currency="USD",
        expense_date="2026-02-12",
    ))
    session.flush()


def test_financial_xlsx_has_summary_and_detail(client, session):
    _seed_financial(session)

    res = client.get(
        "/api/export/financial?start_date=2026-02-01&end_date=2026-02-28&lang=zh&format=xlsx"
    )
    assert res.status_code == 200
    assert "spreadsheetml" in res.headers["content-type"]
    assert "filename=Informe_Ganancias_ZH_" in res.headers["content-disposition"]

    path = "/tmp/test_financial_export.xlsx"
    with open(path, "wb") as fh:
        fh.write(res.content)
    wb = load_workbook(path)
    assert wb.sheetnames == ["汇总", "每日明细"]

    summary = wb["汇总"]
    values = {row[0]: row[1:] for row in summary.iter_rows(min_row=1, values_only=True) if row[0]}
    assert values["总收入"][0] == 100
    assert values["总成本"][0] == 40
    assert values["日常支出"][0] == 10
    assert values["净利润"][0] == 50

    detail = wb["每日明细"]
    rows = list(detail.iter_rows(min_row=1, values_only=True))
    assert rows[0][0] == "订单号"
    assert rows[1][0] == "FIN-001"
    assert rows[1][3] == 100
    assert rows[1][5] == 40
    assert rows[1][6] == 60


def test_financial_csv_is_localized(client, session):
    _seed_financial(session)

    res = client.get(
        "/api/export/financial?start_date=2026-02-01&end_date=2026-02-28&lang=en&format=csv"
    )
    assert res.status_code == 200
    text = res.content.decode("utf-8-sig")
    assert "Profit Report" in text
    assert "Total Revenue" in text
    assert "FIN-001" in text
    assert "100.00" in text


def test_financial_pdf_is_generated(client, session):
    _seed_financial(session)

    res = client.get(
        "/api/export/financial?start_date=2026-02-01&end_date=2026-02-28&lang=es&format=pdf"
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/pdf")
    assert res.content.startswith(b"%PDF-")
    assert "Informe_Ganancias_ES_" in res.headers["content-disposition"]


def test_financial_export_dedupes_legacy_salary_inside_posted_period(client, session):
    _seed_financial(session)
    period = PayrollPeriod(
        period_start="2026-02-01",
        period_end="2026-02-28",
        status="APPROVED",
        cost_status="POSTED",
        cost_total_usd=50,
    )
    session.add(period)
    session.flush()
    session.add(PayrollCost(
        period_id=period.id,
        status="POSTED",
        total_cost_usd=50,
        posted_by="test",
    ))
    session.add(Expense(
        category="Nómina",
        description="legacy salary duplicate",
        amount=30,
        currency="USD",
        expense_date="2026-02-12",
        is_payroll_legacy=True,
    ))
    session.commit()

    res = client.get(
        "/api/export/financial?start_date=2026-02-01&end_date=2026-02-28&lang=zh&format=xlsx"
    )
    assert res.status_code == 200
    path = "/tmp/test_financial_export_dedupe.xlsx"
    with open(path, "wb") as fh:
        fh.write(res.content)
    wb = load_workbook(path)
    summary = wb["汇总"]
    values = {row[0]: row[1:] for row in summary.iter_rows(min_row=1, values_only=True) if row[0]}
    assert values["日常支出"][0] == 10
    assert values["工资成本"][0] == 50
    assert values["净利润"][0] == 0
