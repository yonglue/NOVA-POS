import io
from datetime import date, datetime
from decimal import Decimal

from openpyxl import load_workbook
from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.fiscal.models import TaxBookEntry, TaxBookRun, TaxProfile
from app.main import app
from app.models import (
    AuditLog,
    CashRegisterSession,
    Client,
    Expense,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderRefundRecord,
    PayrollCost,
    PayrollPeriod,
    Product,
    PurchaseOrder,
    Supplier,
)


def _seed_reports(session):
    product = Product(
        code="RPT-SKU-1",
        name="RPT Producto",
        brand="RPT",
        category="RPT",
        stock=10,
        cost_price=20,
        price=30,
        min_stock=3,
    )
    client = Client(
        client_code="RPT-CLI",
        name="RPT Cliente",
        phone="0414-1234567",
        rif_or_cedula="J-12345678-9",
        debt=100,
        credit_limit=50,
        payment_terms=30,
    )
    supplier = Supplier(
        name="RPT Proveedor",
        contact_person="RPT Contacto",
        phone="0414-7654321",
        debt_usd=80,
        credit_limit=100,
        payment_terms=15,
    )
    session.add(product)
    session.add(client)
    session.add(supplier)
    session.flush()

    order = Order(
        order_no="RPT-ORDER-1",
        client_id=client.id,
        client_name=client.name,
        operator="RPT",
        base_amount_usd=100,
        tax_amount_usd=16,
        igtf_amount_usd=0,
        total_usd=116,
        total_bs=104400,
        bcv_rate=900,
        payment_method="CASH_USD",
        status="COMPLETED",
        payment_status="PAID",
        paid_amount_usd=116,
        paid_at_sale_usd=116,
        created_at=datetime(2026, 11, 18, 10, 0),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            code=product.code,
            name=product.name,
            quantity=2,
            price_usd=50,
            subtotal_usd=100,
            cost_price_usd=20,
            tax_rate=0.16,
            base_subtotal_usd=100,
            tax_subtotal_usd=16,
        )
    )
    session.add(
        PurchaseOrder(
            po_no="RPT-PO-1",
            supplier_id=supplier.id,
            status="PARTIALLY_RECEIVED",
            total_amount_usd=100,
            received_amount_usd=50,
            paid_amount_usd=20,
            payment_status="PARTIAL",
            expected_date=date(2026, 11, 20),
            due_date=datetime(2026, 12, 18),
            payment_terms_days=15,
            supplier_invoice_no="RPT-F-001",
            items_json="[]",
            created_at=datetime(2026, 11, 18, 9, 0),
        )
    )
    session.add(
        Expense(
            category="RPT",
            description="RPT Gasto",
            amount=10,
            currency="USD",
            exchange_rate=1,
            payment_method="CASH_USD",
            expense_date="2026-11-18",
            created_by="RPT",
        )
    )
    session.add(
        CashRegisterSession(
            closed_at="2026-11-18 18:00",
            operator="RPT-Cajero",
            bcv_rate_snapshot=900,
            total_revenue_usd=116,
            total_base_amount_usd=100,
            total_iva_amount_usd=16,
            system_cash_usd=100,
            actual_cash_usd=95,
            notes="RPT cierre",
        )
    )
    session.add(
        AuditLog(
            username="RPT",
            role="admin",
            action="RPT_ACTION",
            details="RPT audit",
            created_at="2026-11-18 12:00:00",
        )
    )
    session.flush()


def test_report_center_sales_and_localized_columns(client, session):
    _seed_reports(session)

    res = client.get(
        "/api/reports/center/sales?start_date=2026-11-01&end_date=2026-11-30&lang=zh"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["section"] == "sales"
    assert body["title"] == "销售"
    assert body["total"] == 1
    assert body["rows"][0]["order_no"] == "RPT-ORDER-1"
    assert body["rows"][0]["total_usd"] == 116
    status_col = next(col for col in body["columns"] if col["key"] == "status")
    assert status_col["label"] == "状态"
    assert status_col["value_labels"]["COMPLETED"] == "已完成"
    assert body["totals"]["total_usd"] == 116


def test_report_center_summary_totals(client, session):
    _seed_reports(session)

    res = client.get(
        "/api/reports/center/summary?start_date=2026-11-01&end_date=2026-11-30&lang=es"
    )
    assert res.status_code == 200
    summary = res.json()["summary"]
    assert summary["revenue_net"] == 100
    assert summary["revenue_total"] == 116
    assert summary["cost"] == 40
    assert summary["gross_profit"] == 60
    assert summary["expenses"] == 10
    assert summary["net_profit"] == 50
    assert summary["orders"] == 1
    assert summary["ar"] == 100
    assert summary["ap"] == 80
    assert summary["inventory_cost"] == 200
    assert summary["low_stock"] == 0


def test_report_center_summary_all_time_includes_full_history(client, session):
    _seed_reports(session)

    res = client.get("/api/reports/center/summary?all_time=true&lang=es")
    assert res.status_code == 200
    body = res.json()
    assert body["start_date"] == "1970-01-01"
    summary = body["summary"]
    assert summary["revenue_net"] == 100
    assert summary["expenses"] == 10
    assert summary["net_profit"] == 50
    assert summary["orders"] == 1


def test_financial_daily_matches_summary_totals(client, session):
    _seed_reports(session)

    summary_res = client.get(
        "/api/reports/center/summary?start_date=2026-11-01&end_date=2026-11-30&lang=es"
    )
    summary = summary_res.json()["summary"]

    daily_res = client.get(
        "/api/reports/center/financial-daily?start_date=2026-11-01&end_date=2026-11-30"
    )
    assert daily_res.status_code == 200
    payload = daily_res.json()
    assert len(payload["days"]) == 30
    assert round(sum(d["revenue_net"] for d in payload["days"]), 2) == summary["revenue_net"]
    assert round(sum(d["cost"] for d in payload["days"]), 2) == summary["cost"]
    assert round(sum(d["gross_profit"] for d in payload["days"]), 2) == summary["gross_profit"]
    assert round(sum(p["amount_usd"] for p in payload["payments"]), 2) == summary["collected"]
    assert payload["payments"][0]["method"] == "CASH_USD"


def test_report_center_summary_subtracts_posted_payroll(client, session):
    _seed_reports(session)
    period = PayrollPeriod(
        period_start="2026-11-01",
        period_end="2026-11-30",
        status="APPROVED",
        cost_status="POSTED",
        cost_total_usd=5,
    )
    session.add(period)
    session.flush()
    session.add(PayrollCost(
        period_id=period.id,
        status="POSTED",
        total_cost_usd=5,
        posted_by="test",
    ))
    session.commit()

    res = client.get(
        "/api/reports/center/summary?start_date=2026-11-01&end_date=2026-11-30&lang=es"
    )
    assert res.status_code == 200
    summary = res.json()["summary"]
    assert summary["operating_expenses"] == 10
    assert summary["payroll"] == 5
    assert summary["expenses"] == 15
    assert summary["net_profit"] == 45


def test_report_center_sections_have_data(client, session):
    _seed_reports(session)
    expected = {
        "purchases": "RPT-PO-1",
        "inventory": "RPT-SKU-1",
        "clients": "RPT Cliente",
        "suppliers": "RPT Proveedor",
        "cash": "RPT-Cajero",
        "expenses": "RPT Gasto",
        "audit": "RPT_ACTION",
    }
    for section, marker in expected.items():
        res = client.get(
            f"/api/reports/center/{section}?start_date=2026-11-01&end_date=2026-11-30&lang=es"
        )
        assert res.status_code == 200, section
        body = res.json()
        assert body["total"] >= 1, section
        assert marker in str(body["rows"]), section


def test_report_center_permission_is_section_scoped(client, session):
    _seed_reports(session)

    def staff_actor():
        return Actor(username="staff_rpt", role="staff", permissions=["clients:view"])

    app.dependency_overrides[get_current_actor] = staff_actor
    try:
        assert client.get("/api/reports/center/summary").status_code == 403
        assert client.get("/api/reports/center/sales").status_code == 403
        available = client.get("/api/reports/available").json()["sections"]
        assert [section["key"] for section in available] == ["clients"]
        clients_res = client.get("/api/reports/center/clients")
        assert clients_res.status_code == 200
        clients_body = clients_res.json()
        assert "phone" not in [column["key"] for column in clients_body["columns"]]
        assert "0414-1234567" not in str(clients_body["rows"])
        assert client.get("/api/reports/center/inventory").status_code == 403
        all_res = client.get("/api/export/reportes?section=all&format=xlsx")
        assert all_res.status_code == 200
        path = "/tmp/test_report_staff_all.xlsx"
        with open(path, "wb") as fh:
            fh.write(all_res.content)
        wb = load_workbook(path)
        assert wb.sheetnames == ["Clientes"]
        assert "0414-1234567" not in str(
            [cell.value for row in wb["Clientes"].iter_rows() for cell in row]
        )
        clients_csv = client.get("/api/export/reportes?section=clients&format=csv")
        assert clients_csv.status_code == 200
        assert "0414-1234567" not in clients_csv.text
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )


def test_clients_manage_permission_keeps_report_phone(client, session):
    _seed_reports(session)

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="client_manager", role="staff", permissions=["clients:view", "clients:manage"]
    )
    try:
        body = client.get("/api/reports/center/clients").json()
        assert "phone" in [column["key"] for column in body["columns"]]
        assert "0414-1234567" in str(body["rows"])
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )


def test_report_export_all_has_one_sheet_per_section(client, session):
    _seed_reports(session)

    res = client.get(
        "/api/export/reportes?section=all&format=xlsx&lang=zh"
        "&start_date=2026-11-01&end_date=2026-11-30"
    )
    assert res.status_code == 200
    assert "spreadsheetml" in res.headers["content-type"]
    path = "/tmp/test_report_center_all.xlsx"
    with open(path, "wb") as fh:
        fh.write(res.content)
    wb = load_workbook(path)
    assert wb.sheetnames == [
        "汇总",
        "销售",
        "销售台账",
        "采购台账",
        "IVA 汇总",
        "采购",
        "库存",
        "客户",
        "供应商",
        "收银",
        "支出",
        "审计",
    ]
    assert wb["销售"]["A2"].value == "RPT-ORDER-1"
    assert "无已锁版税簿" in (wb["销售台账"]["A2"].value or "")
    assert "无已锁版税簿" in (wb["采购台账"]["A2"].value or "")
    assert "无已锁版税簿" in (wb["IVA 汇总"]["A2"].value or "")


def test_report_summary_pdf(client, session):
    _seed_reports(session)

    res = client.get(
        "/api/export/reportes?section=summary&format=pdf&lang=zh"
        "&start_date=2026-11-01&end_date=2026-11-30"
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF")
    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=res.content, filetype="pdf"))
    assert "$" not in text
    res = client.get("/api/reports/center/sales/reports?lang=es")
    assert res.status_code == 200
    body = res.json()
    assert body["section"] == "sales"
    assert [item["key"] for item in body["reports"]] == [
        "overview",
        "products",
        "daily",
        "sellers",
        "payments",
        "items",
        "refunds",
        "orders",
    ]
    assert body["reports"][1]["title"] == "Por producto"
    assert body["reports"][1]["modes"] == ["resumido", "detallado"]

    cash = client.get("/api/reports/center/cash/reports?lang=zh").json()
    assert [item["key"] for item in cash["reports"]] == [
        "sessions",
        "daily",
        "by_cashier",
        "audit",
    ]


def test_sales_analysis_reports_use_real_items(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-01&end_date=2026-11-30&lang=zh"

    overview = client.get(f"/api/reports/center/sales?report=overview&{params}").json()
    assert overview["report"] == "overview"
    assert len(overview["kpis"]) == 8
    assert overview["top_products"][0]["name"] == "RPT Producto"
    assert overview["top_products"][0]["qty"] == 2
    assert overview["top_products"][0]["amount"] == 100

    products = client.get(f"/api/reports/center/sales?report=products&{params}").json()
    assert products["mode"] == "resumido"
    assert products["total"] == 1
    row = products["rows"][0]
    assert row["units"] == 2
    assert row["revenue"] == 100
    assert row["cost"] == 40
    assert row["profit"] == 60
    assert row["margin"] == 150.0
    assert row["rank"] == 1

    daily = client.get(f"/api/reports/center/sales?report=daily&{params}").json()
    assert daily["title"] == "按日"
    assert daily["rows"][0]["units"] == 2
    assert daily["rows"][0]["revenue_net"] == 100
    assert daily["rows"][0]["cost"] == 40

    payments = client.get(f"/api/reports/center/sales?report=payments&{params}").json()
    assert payments["rows"][0]["amount"] == 116
    assert payments["rows"][0]["orders"] == 1


def test_cash_analysis_reports(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-01&end_date=2026-11-30&lang=es"

    daily = client.get(f"/api/reports/center/cash?report=daily&{params}").json()
    assert daily["rows"][0]["sessions"] == 1
    assert daily["rows"][0]["difference"] == -5

    by_cashier = client.get(f"/api/reports/center/cash?report=by_cashier&{params}").json()
    assert by_cashier["rows"][0]["operator"] == "RPT-Cajero"
    assert by_cashier["rows"][0]["difference"] == -5


def test_sales_analysis_export(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-01&end_date=2026-11-30&lang=es"

    res = client.get(
        f"/api/export/reportes?section=sales&report=products&mode=detallado&format=xlsx&{params}"
    )
    assert res.status_code == 200
    path = "/tmp/test_sales_products.xlsx"
    with open(path, "wb") as fh:
        fh.write(res.content)
    wb = load_workbook(path)
    assert wb.sheetnames
    assert wb[wb.sheetnames[0]]["C2"].value == "RPT-SKU-1"

    overview = client.get(
        f"/api/export/reportes?section=sales&report=overview&format=xlsx&{params}"
    )
    assert overview.status_code == 200
    assert "spreadsheetml" in overview.headers["content-type"]

    pdf = client.get(
        f"/api/export/reportes?section=sales&report=products&format=pdf&{params}"
    )
    assert pdf.status_code == 400


def test_multi_report_export_has_index_and_selected_sheets(client, session):
    _seed_reports(session)
    res = client.get(
        "/api/export/reportes?reports=summary,sales:overview,sales:products,cash:by_cashier"
        "&format=xlsx&lang=es&start_date=2026-11-01&end_date=2026-11-30"
    )
    assert res.status_code == 200
    path = "/tmp/test_multi_reports.xlsx"
    with open(path, "wb") as fh:
        fh.write(res.content)
    wb = load_workbook(path)
    assert wb.sheetnames[0] == "Índice"
    assert len(wb.sheetnames) >= 5
    index = wb["Índice"]
    assert index["A2"].value
    assert index["D2"].value > 0

    assert client.get(
        "/api/export/reportes?reports=summary&format=csv"
    ).status_code == 400


def test_sales_item_detail_filters_by_operator(client, session):
    _seed_reports(session)
    second = Order(
        order_no="RPT-ORDER-2",
        client_name="RPT Cliente 2",
        operator="RPT-Cajero-2",
        base_amount_usd=40,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=40,
        total_bs=36000,
        bcv_rate=900,
        payment_method="CASH_USD",
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime(2026, 11, 18, 11, 0),
    )
    session.add(second)
    session.flush()
    session.add(
        OrderItem(
            order_id=second.id,
            code="RPT-SKU-2",
            name="RPT Producto 2",
            quantity=1,
            price_usd=40,
            subtotal_usd=40,
            cost_price_usd=15,
            tax_rate=0,
            base_subtotal_usd=40,
            tax_subtotal_usd=0,
        )
    )
    session.commit()

    params = "start_date=2026-11-18&end_date=2026-11-18&lang=es"
    operators = client.get(f"/api/reports/center/sales/operators?{params}").json()
    assert operators["operators"] == ["RPT", "RPT-Cajero-2"]

    items = client.get(
        f"/api/reports/center/sales?report=items&operator=RPT-Cajero-2&{params}"
    ).json()
    assert items["total"] == 1
    assert items["rows"][0]["order_no"] == "RPT-ORDER-2"
    assert items["rows"][0]["operator"] == "RPT-Cajero-2"
    assert items["rows"][0]["name"] == "RPT Producto 2"

    orders = client.get(
        f"/api/reports/center/sales?report=orders&operator=RPT-Cajero-2&{params}"
    ).json()
    assert orders["total"] == 1
    assert orders["rows"][0]["order_no"] == "RPT-ORDER-2"

    exported = client.get(
        f"/api/export/reportes?section=sales&report=items&format=csv&operator=RPT-Cajero-2&{params}"
    )
    assert exported.status_code == 200, exported.text
    body = exported.content.decode("utf-8-sig")
    assert "RPT-ORDER-2" in body
    assert "RPT-ORDER-1" not in body


def test_refunded_sales_stay_in_detail_and_orders(client, session):
    _seed_reports(session)
    refunded = Order(
        order_no="RPT-ORDER-REFUNDED",
        client_name="RPT Cliente devuelto",
        operator="RPT-Cajero-2",
        base_amount_usd=30,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=30,
        total_bs=27000,
        bcv_rate=900,
        payment_method="CASH_USD",
        status="REFUNDED",
        payment_status="PAID",
        created_at=datetime(2026, 11, 18, 12, 0),
    )
    pending = Order(
        order_no="RPT-ORDER-PENDING",
        client_name="RPT Cliente pendiente",
        operator="RPT-Cajero-2",
        base_amount_usd=20,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=20,
        total_bs=18000,
        bcv_rate=900,
        payment_method="CASH_USD",
        status="PENDING",
        payment_status="UNPAID",
        created_at=datetime(2026, 11, 18, 13, 0),
    )
    session.add(refunded)
    session.add(pending)
    session.flush()
    session.add(
        OrderItem(
            order_id=refunded.id,
            code="RPT-SKU-REF",
            name="RPT Producto devuelto",
            quantity=1,
            price_usd=30,
            subtotal_usd=30,
            cost_price_usd=10,
            tax_rate=0,
            base_subtotal_usd=30,
            tax_subtotal_usd=0,
        )
    )
    session.commit()

    params = "start_date=2026-11-18&end_date=2026-11-18&lang=es"
    items = client.get(
        f"/api/reports/center/sales?report=items&operator=RPT-Cajero-2&{params}"
    ).json()
    assert items["total"] == 1
    assert items["rows"][0]["order_no"] == "RPT-ORDER-REFUNDED"
    assert items["rows"][0]["status"] == "REFUNDED"

    orders = client.get(
        f"/api/reports/center/sales?report=orders&operator=RPT-Cajero-2&{params}"
    ).json()
    assert orders["total"] == 1
    assert orders["rows"][0]["order_no"] == "RPT-ORDER-REFUNDED"
    assert orders["rows"][0]["status"] == "REFUNDED"


def test_sales_detail_totals_cover_all_pages(client, session):
    _seed_reports(session)
    second = Order(
        order_no="RPT-ORDER-PAGE-2",
        client_name="RPT Cliente pagina",
        operator="RPT-Cajero-2",
        base_amount_usd=40,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=40,
        total_bs=36000,
        bcv_rate=900,
        payment_method="CASH_USD",
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime(2026, 11, 18, 11, 0),
    )
    session.add(second)
    session.flush()
    session.add(
        OrderItem(
            order_id=second.id,
            code="RPT-SKU-PAGE",
            name="RPT Producto pagina",
            quantity=1,
            price_usd=40,
            subtotal_usd=40,
            cost_price_usd=15,
            tax_rate=0,
            base_subtotal_usd=40,
            tax_subtotal_usd=0,
        )
    )
    session.commit()

    params = "start_date=2026-11-18&end_date=2026-11-18&lang=es&page=1&page_size=1"
    first = client.get(f"/api/reports/center/sales?report=items&{params}").json()
    assert first["total"] == 2
    assert len(first["rows"]) == 1
    assert first["totals"]["revenue"] == 140.0
    assert next(k for k in first["kpis"] if k["key"] == "revenue")["value"] == 140.0

    second_page = client.get(
        f"/api/reports/center/sales?report=items&{params.replace('page=1', 'page=2')}"
    ).json()
    assert second_page["totals"]["revenue"] == 140.0
    assert next(k for k in second_page["kpis"] if k["key"] == "revenue")["value"] == 140.0


def test_cash_reports_filter_by_cashier(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-18&end_date=2026-11-18&lang=es"
    sessions = client.get(
        f"/api/reports/center/cash?operator=RPT-Cajero&{params}"
    ).json()
    assert sessions["total"] == 1
    assert sessions["rows"][0]["operator"] == "RPT-Cajero"
    assert sessions["rows"][0]["id"] > 0

    other = client.get(
        f"/api/reports/center/cash?operator=Otro&{params}"
    ).json()
    assert other["total"] == 0

    by_cashier = client.get(
        f"/api/reports/center/cash?report=by_cashier&operator=RPT-Cajero&{params}"
    ).json()
    assert by_cashier["total"] == 1
    assert by_cashier["rows"][0]["operator"] == "RPT-Cajero"


def test_purchase_report_maps_utc_timestamp_to_venezuela_business_day(client, session):
    _seed_reports(session)
    supplier = session.exec(select(Supplier).where(Supplier.name == "RPT Proveedor")).one()
    supplier.rif_or_cedula = "J-12345678-9"
    session.add(supplier)
    # 2026-11-18 22:00 委内瑞拉时间，存库为 2026-11-19 02:00 UTC。
    session.add(
        PurchaseOrder(
            po_no="RPT-PO-LATE",
            supplier_id=supplier.id,
            status="PARTIALLY_RECEIVED",
            total_amount_usd=50,
            received_amount_usd=0,
            paid_amount_usd=0,
            payment_status="UNPAID",
            payment_terms_days=15,
            items_json="[]",
            created_at=datetime(2026, 11, 19, 2, 0),
        )
    )
    session.commit()

    day_18 = client.get(
        "/api/reports/center/purchases?start_date=2026-11-18&end_date=2026-11-18&lang=es"
    ).json()
    assert day_18["total"] == 2
    assert {row["po_no"] for row in day_18["rows"]} == {"RPT-PO-1", "RPT-PO-LATE"}

    day_19 = client.get(
        "/api/reports/center/purchases?start_date=2026-11-19&end_date=2026-11-19&lang=es"
    ).json()
    assert day_19["total"] == 0


def _tax_book_profile(session):
    profile = session.exec(select(TaxProfile)).first()
    if profile is None:
        profile = TaxProfile(
            store_key="default",
            legal_name="RPT Tax C.A.",
            rif="J-12345678-9",
            taxpayer_type="ORDINARY",
            period_frequency="MONTHLY",
        )
        session.add(profile)
        session.flush()
    return profile


def _add_tax_book_run(
    session,
    *,
    book,
    period_start,
    period_end,
    entries,
    status="LOCKED",
    version=1,
):
    profile = _tax_book_profile(session)
    run = TaxBookRun(
        tax_profile_id=profile.id,
        book=book,
        period_start=period_start,
        period_end=period_end,
        period_kind="MONTHLY",
        version=version,
        status=status,
        is_empty=not entries,
    )
    session.add(run)
    session.flush()
    sums = {
        key: Decimal("0")
        for key in (
            "base_bs",
            "exempt_bs",
            "iva_bs",
            "igtf_bs",
            "total_bs",
            "retencion_bs",
        )
    }
    for index, spec in enumerate(entries, start=1):
        entry = TaxBookEntry(
            run_id=run.id,
            source_type=spec.get(
                "source_type",
                "FISCAL_DOCUMENT" if book == "SALES" else "PURCHASE_ORDER",
            ),
            source_id=spec.get("source_id", index),
            doc_no=spec.get("doc_no", f"{book}-{index}"),
            control_no=spec.get("control_no"),
            party_name=spec.get("party_name", "RPT Cliente"),
            party_rif=spec.get("party_rif", "J-12345678-9"),
            party_rif_source=spec.get("party_rif_source", "SNAPSHOT"),
            base_bs=spec.get("base_bs", Decimal("0")),
            exempt_bs=spec.get("exempt_bs", Decimal("0")),
            iva_bs=spec.get("iva_bs", Decimal("0")),
            igtf_bs=spec.get("igtf_bs", Decimal("0")),
            total_bs=spec.get("total_bs", Decimal("0")),
            aliquot=spec.get("aliquot", Decimal("16")),
            retencion_pct=spec.get("retencion_pct", Decimal("0")),
            retencion_bs=spec.get("retencion_bs", Decimal("0")),
            retencion_role=spec.get("retencion_role", "NONE"),
            additional_iva_pct=spec.get("additional_iva_pct", Decimal("0")),
            additional_iva_bs=spec.get("additional_iva_bs", Decimal("0")),
            bcv_rate_audit=spec.get("bcv_rate_audit", Decimal("36.5")),
            row_flags=spec.get("row_flags"),
            created_at=spec.get("created_at", datetime(2026, 11, 18, 10, 0)),
        )
        session.add(entry)
        for key in sums:
            sums[key] += Decimal(str(spec.get(key, 0) or 0))
    for key, value in sums.items():
        setattr(run, key, value)
    session.flush()
    return run


def test_sales_book_uses_locked_tax_book_and_exports(client, session):
    _seed_reports(session)
    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        entries=[
            {
                "source_id": 101,
                "doc_no": "F-TAX-1",
                "control_no": "C-TAX-1",
                "party_name": "Cliente Tax",
                "party_rif": "V-12345678-9",
                "base_bs": Decimal("100"),
                "iva_bs": Decimal("16"),
                "total_bs": Decimal("116"),
                "aliquot": Decimal("16"),
                "retencion_pct": Decimal("75"),
                "retencion_bs": Decimal("12"),
                "retencion_role": "WITHHELD_FROM_US",
                "bcv_rate_audit": Decimal("36.5"),
                "created_at": datetime(2026, 11, 18, 10, 0),
            },
            {
                "source_id": 102,
                "doc_no": "NC-TAX-1",
                "control_no": "C-NC-1",
                "party_name": "Cliente Tax",
                "party_rif": "V-12345678-9",
                "base_bs": Decimal("-50"),
                "iva_bs": Decimal("-8"),
                "total_bs": Decimal("-58"),
                "aliquot": Decimal("16"),
                "retencion_pct": Decimal("75"),
                "retencion_bs": Decimal("-6"),
                "retencion_role": "WITHHELD_FROM_US",
                "bcv_rate_audit": Decimal("36.5"),
                "row_flags": '["CREDIT_NOTE"]',
                "created_at": datetime(2026, 11, 18, 11, 0),
            },
        ],
    )
    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        status="DRAFT",
        version=2,
        entries=[
            {"source_id": 901, "doc_no": "DRAFT-TAX-1", "total_bs": Decimal("999")}
        ],
    )
    session.commit()

    data = client.get(
        "/api/reports/center/sales_book?start_date=2026-11-18&end_date=2026-11-18&lang=es"
    ).json()
    assert data["total"] == 2
    assert {row["doc_no"] for row in data["rows"]} == {"F-TAX-1", "NC-TAX-1"}
    assert "RPT-ORDER-1" not in str(data["rows"])
    invoice = next(row for row in data["rows"] if row["doc_no"] == "F-TAX-1")
    credit = next(row for row in data["rows"] if row["doc_no"] == "NC-TAX-1")
    assert invoice["doc_type"] == "INVOICE"
    assert credit["doc_type"] == "CREDIT_NOTE"
    assert invoice["base_bs"] == 100.0
    assert invoice["exempt_bs"] == 0.0
    assert invoice["iva_bs"] == 16.0
    assert invoice["igtf_bs"] == 0.0
    assert invoice["total_bs"] == 116.0
    assert invoice["retencion_bs"] == 12.0
    assert invoice["bcv_rate_audit"] == 36.5
    assert invoice["base_usd"] == 2.74
    assert invoice["total_usd"] == 3.18
    assert invoice["row_flags"] == []
    assert credit["total_bs"] == -58.0
    assert credit["row_flags"] == ["CREDIT_NOTE"]
    assert data["totals"]["base_bs"] == 50.0
    assert data["totals"]["iva_bs"] == 8.0
    assert data["totals"]["total_bs"] == 58.0
    assert data["totals"]["retencion_bs"] == 6.0
    assert data["totals"]["total_usd"] == 1.59
    assert data["summary"]["tax_book_state"] == "LOCKED"
    assert data["summary"]["invoice_count"] == 1
    assert data["summary"]["credit_note_count"] == 1
    column_keys = {col["key"] for col in data["columns"]}
    assert {
        "base_bs",
        "exempt_bs",
        "iva_bs",
        "igtf_bs",
        "total_bs",
        "retencion_bs",
        "row_flags",
    } <= column_keys
    assert "order_no" not in column_keys

    xlsx = client.get(
        "/api/export/reportes?section=sales_book&format=xlsx&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"
    ws = load_workbook(io.BytesIO(xlsx.content)).active
    headers = [cell.value for cell in ws[1]]
    assert "Base imponible (Bs.)" in headers
    assert "F-TAX-1" in str([[cell.value for cell in row] for row in ws.iter_rows()])

    csv_resp = client.get(
        "/api/export/reportes?section=sales_book&format=csv&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert csv_resp.status_code == 200
    assert "F-TAX-1" in csv_resp.text

    pdf = client.get(
        "/api/export/reportes?section=sales_book&format=pdf&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"
    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=pdf.content, filetype="pdf"))
    assert "Base Bs." in text
    assert "Total Bs." in text


def test_sales_book_pdf_renders_all_rows_past_200(client, session):
    """PDF 明细不能静默截断在 200 行；跨页后最后一行仍须存在。"""
    import fitz

    entries = []
    for i in range(1, 202):
        entries.append(
            {
                "source_id": i,
                "doc_no": f"MASS-{i:03d}",
                "party_name": "Consumidor final",
                "base_bs": Decimal("100"),
                "iva_bs": Decimal("16"),
                "total_bs": Decimal("116"),
                "bcv_rate_audit": Decimal("36.5"),
                "created_at": datetime(2026, 11, 20, 10, 0),
            }
        )
    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        entries=entries,
    )
    session.commit()
    pdf = client.get(
        "/api/export/reportes?section=sales_book&format=pdf&lang=es"
        "&start_date=2026-11-20&end_date=2026-11-20"
    )
    assert pdf.status_code == 200
    doc = fitz.open(stream=pdf.content, filetype="pdf")
    assert len(doc) > 1
    text = "".join(page.get_text() for page in doc)
    assert "MASS-200" in text
    assert "MASS-201" in text


def test_purchase_book_uses_locked_tax_book_and_exports(client, session):
    _seed_reports(session)
    _add_tax_book_run(
        session,
        book="PURCHASES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        entries=[
            {
                "source_id": 201,
                "doc_no": "FAC-RPT-1",
                "party_name": "RPT Proveedor",
                "party_rif": "J-12345678-9",
                "base_bs": Decimal("100"),
                "iva_bs": Decimal("16"),
                "igtf_bs": Decimal("4"),
                "total_bs": Decimal("120"),
                "retencion_bs": Decimal("12"),
                "bcv_rate_audit": Decimal("36.5"),
                "row_flags": '["PURCHASE_RETENCION_75"]',
            }
        ],
    )
    session.commit()
    data = client.get(
        "/api/reports/center/purchases_book?start_date=2026-11-18&end_date=2026-11-18&lang=es"
    ).json()
    assert data["total"] == 1
    row = data["rows"][0]
    assert row["doc_no"] == "FAC-RPT-1"
    assert row["party_name"] == "RPT Proveedor"
    assert row["party_rif"] == "J-12345678-9"
    assert row["base_bs"] == 100.0
    assert row["iva_bs"] == 16.0
    assert row["igtf_bs"] == 4.0
    assert row["total_bs"] == 120.0
    assert row["retencion_bs"] == 12.0
    assert row["total_usd"] == 3.29
    assert row["row_flags"] == ["PURCHASE_RETENCION_75"]
    assert data["totals"]["iva_bs"] == 16.0
    assert data["totals"]["igtf_bs"] == 4.0
    assert data["totals"]["total_bs"] == 120.0
    assert data["summary"]["tax_book_state"] == "LOCKED"
    assert "RPT-PO-1" not in str(data["rows"])

    xlsx = client.get(
        "/api/export/reportes?section=purchases_book&format=xlsx&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"
    csv_resp = client.get(
        "/api/export/reportes?section=purchases_book&format=csv&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert csv_resp.status_code == 200
    assert "FAC-RPT-1" in csv_resp.text
    pdf = client.get(
        "/api/export/reportes?section=purchases_book&format=pdf&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"
    import fitz

    doc = fitz.open(stream=pdf.content, filetype="pdf")
    page = doc[0]
    assert page.rect.width > page.rect.height, "Libro de Compras PDF 应为横向 A4"
    text = page.get_text()
    for label in ("Base Bs.", "IVA Bs.", "IGTF Bs.", "Total Bs."):
        assert label in text
    assert "3.29" in text


def test_tax_book_report_requires_locked_and_uses_highest_locked_version(client, session):
    _seed_reports(session)
    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        status="DRAFT",
        version=2,
        entries=[
            {"source_id": 1, "doc_no": "DRAFT-ONLY", "total_bs": Decimal("999")}
        ],
    )
    session.commit()
    data = client.get(
        "/api/reports/center/sales_book?start_date=2026-11-01&end_date=2026-11-30&lang=zh"
    ).json()
    assert data["total"] == 0
    assert data["rows"] == []
    assert data["summary"]["tax_book_state"] == "NO_LOCKED_RUN"
    assert "无已锁版税簿" in data["scope_note"]
    assert "无已锁版税簿" in data["summary"]["message"]

    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        status="LOCKED",
        version=1,
        entries=[{"source_id": 2, "doc_no": "LOCKED-V1", "total_bs": Decimal("116")}],
    )
    session.commit()
    data = client.get(
        "/api/reports/center/sales_book?start_date=2026-11-01&end_date=2026-11-30&lang=zh"
    ).json()
    assert data["total"] == 1
    assert data["rows"][0]["doc_no"] == "LOCKED-V1"
    assert data["summary"]["tax_book_state"] == "LOCKED"

    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        status="LOCKED",
        version=3,
        entries=[{"source_id": 3, "doc_no": "LOCKED-V3", "total_bs": Decimal("232")}],
    )
    session.commit()
    data = client.get(
        "/api/reports/center/sales_book?start_date=2026-11-01&end_date=2026-11-30&lang=zh"
    ).json()
    assert data["total"] == 1
    assert data["rows"][0]["doc_no"] == "LOCKED-V3"
    assert data["rows"][0]["total_bs"] == 232.0
    assert data["summary"]["locked_run_count"] == 1
    out_of_range = client.get(
        "/api/reports/center/sales_book?start_date=2026-12-01&end_date=2026-12-31&lang=zh"
    ).json()
    assert out_of_range["total"] == 0
    assert out_of_range["summary"]["tax_book_state"] == "NO_LOCKED_RUN"


def test_vat_summary_uses_locked_tax_books_by_month_and_exports(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-01&end_date=2026-11-30&lang=zh"
    empty = client.get(f"/api/reports/center/vat_summary?{params}").json()
    assert empty["total"] == 0
    assert empty["rows"] == []
    assert empty["summary"]["tax_book_state"] == "NO_LOCKED_RUN"
    assert "无已锁版税簿" in empty["scope_note"]

    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        entries=[
            {
                "source_id": 11,
                "doc_no": "F-VAT-1",
                "base_bs": Decimal("100"),
                "iva_bs": Decimal("16"),
                "total_bs": Decimal("116"),
                "retencion_bs": Decimal("12"),
                "bcv_rate_audit": Decimal("36.5"),
                "created_at": datetime(2026, 11, 18, 10, 0),
            },
            {
                "source_id": 12,
                "doc_no": "F-VAT-EX",
                "exempt_bs": Decimal("50"),
                "total_bs": Decimal("50"),
                "bcv_rate_audit": Decimal("36.5"),
                "created_at": datetime(2026, 11, 18, 11, 0),
            },
        ],
    )
    _add_tax_book_run(
        session,
        book="PURCHASES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        entries=[
            {
                "source_id": 21,
                "doc_no": "FAC-VAT-1",
                "party_name": "RPT Proveedor",
                "party_rif": "J-12345678-9",
                "base_bs": Decimal("200"),
                "iva_bs": Decimal("32"),
                "igtf_bs": Decimal("4"),
                "total_bs": Decimal("236"),
                "retencion_bs": Decimal("24"),
                "bcv_rate_audit": Decimal("36.5"),
            }
        ],
    )
    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        status="DRAFT",
        version=2,
        entries=[{"source_id": 13, "doc_no": "DRAFT-VAT", "total_bs": Decimal("999")}],
    )
    _add_tax_book_run(
        session,
        book="SALES",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        entries=[{"source_id": 14, "doc_no": "F-DEC", "total_bs": Decimal("500")}],
    )
    session.commit()

    data = client.get(f"/api/reports/center/vat_summary?{params}").json()
    assert data["total"] == 1
    assert data["rows"][0]["month"] == "2026-11"
    row = data["rows"][0]
    for key, value in {
        "sales_base_bs": 100.0,
        "sales_exempt_bs": 50.0,
        "sales_iva_bs": 16.0,
        "sales_igtf_bs": 0.0,
        "sales_total_bs": 166.0,
        "sales_retencion_bs": 12.0,
        "sales_base_usd": 2.74,
        "sales_exempt_usd": 1.37,
        "sales_iva_usd": 0.44,
        "sales_igtf_usd": 0.0,
        "sales_total_usd": 4.55,
        "purchases_base_bs": 200.0,
        "purchases_exempt_bs": 0.0,
        "purchases_iva_bs": 32.0,
        "purchases_igtf_bs": 4.0,
        "purchases_total_bs": 236.0,
        "purchases_retencion_bs": 24.0,
        "purchases_base_usd": 5.48,
        "purchases_exempt_usd": 0.0,
        "purchases_iva_usd": 0.88,
        "purchases_igtf_usd": 0.11,
        "purchases_total_usd": 6.47,
    }.items():
        assert row[key] == value, key
    assert data["totals"]["sales_iva_bs"] == 16.0
    assert data["totals"]["purchases_total_bs"] == 236.0
    assert data["summary"]["tax_book_state"] == "LOCKED"
    assert data["summary"]["month_count"] == 1
    assert data["summary"]["sales_document_count"] == 2
    assert data["summary"]["purchase_document_count"] == 1
    assert "TaxBook" in data["scope_note"]

    xlsx = client.get(f"/api/export/reportes?section=vat_summary&format=xlsx&{params}")
    assert xlsx.status_code == 200
    ws = load_workbook(io.BytesIO(xlsx.content)).active
    assert ws["A2"].value == "2026-11"
    headers = [cell.value for cell in ws[1]]
    labels = {col["key"]: col["label"] for col in data["columns"]}
    iva_col = headers.index(labels["sales_iva_bs"]) + 1
    assert ws.cell(row=2, column=iva_col).value == 16

    csv_resp = client.get(f"/api/export/reportes?section=vat_summary&format=csv&{params}")
    assert csv_resp.status_code == 200
    assert "2026-11" in csv_resp.text

    pdf = client.get(f"/api/export/reportes?section=vat_summary&format=pdf&{params}")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"



def test_report_filters_options_and_rows(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-01&end_date=2026-11-30&lang=es"

    purchase_filters = client.get(
        f"/api/reports/center/purchases/filters?{params}"
    ).json()["filters"]
    keys = {item["key"] for item in purchase_filters}
    assert {"supplier_id", "status", "payment_status"} <= keys
    supplier_filter = next(item for item in purchase_filters if item["key"] == "supplier_id")
    supplier_id = supplier_filter["options"][0]["value"]

    purchases = client.get(
        f"/api/reports/center/purchases?supplier_id={supplier_id}&status=PARTIALLY_RECEIVED&{params}"
    ).json()
    assert purchases["total"] == 1
    assert purchases["rows"][0]["supplier_id"] == int(supplier_id)
    assert client.get(
        f"/api/reports/center/purchases?status=RECEIVED&{params}"
    ).json()["total"] == 0

    inventory = client.get(
        f"/api/reports/center/inventory?category=RPT&brand=RPT&stock_status=low&{params}"
    ).json()
    assert inventory["total"] == 0
    assert client.get(
        f"/api/reports/center/inventory?category=RPT&brand=RPT&{params}"
    ).json()["total"] == 1

    clients = client.get(
        f"/api/reports/center/clients?client_type=Regular&debt_status=over_limit&{params}"
    ).json()
    assert clients["total"] == 1
    assert client.get(
        f"/api/reports/center/clients?debt_status=no_debt&{params}"
    ).json()["total"] == 0

    suppliers = client.get(
        f"/api/reports/center/suppliers?debt_status=with_debt&{params}"
    ).json()
    assert suppliers["total"] == 1
    assert client.get(
        f"/api/reports/center/suppliers?debt_status=over_limit&{params}"
    ).json()["total"] == 0

    expenses = client.get(
        f"/api/reports/center/expenses?category=RPT&payment_method=CASH_USD&{params}"
    ).json()
    assert expenses["total"] == 1
    assert client.get(
        f"/api/reports/center/expenses?category=RPT&payment_method=ZELLE&{params}"
    ).json()["total"] == 0

    audit = client.get(
        f"/api/reports/center/audit?username=RPT&action=RPT_ACTION&{params}"
    ).json()
    assert audit["total"] == 1
    assert client.get(
        f"/api/reports/center/audit?action=OTHER&{params}"
    ).json()["total"] == 0

    csv_res = client.get(
        f"/api/export/reportes?section=expenses&format=csv&category=RPT&{params}"
    )
    assert csv_res.status_code == 200
    assert "RPT" in csv_res.text



def test_report_drill_endpoints(client, session):
    _seed_reports(session)
    params = "start_date=2026-11-01&end_date=2026-11-30&lang=es"

    purchase = client.get(f"/api/reports/center/purchases?{params}").json()
    po_id = purchase["rows"][0]["id"]
    detail = client.get(f"/api/purchase-orders/{po_id}")
    assert detail.status_code == 200
    assert detail.json()["po_no"] == "RPT-PO-1"
    assert detail.json()["supplier_name"] == "RPT Proveedor"

    inventory = client.get(f"/api/reports/center/inventory?{params}").json()
    product_id = inventory["rows"][0]["id"]
    tx = InventoryTransaction(
        part_id=product_id,
        part_code="RPT-SKU-1",
        part_name="RPT Producto",
        type="OUT",
        quantity=1,
        balance_after=9,
        unit_price=20,
        total_amount=20,
        customer_or_supplier="RPT Cliente",
        reason="RPT salida",
        operator="RPT",
    )
    session.add(tx)
    session.flush()
    movements = client.get(f"/api/reports/center/inventory/{product_id}/movements")
    assert movements.status_code == 200
    body = movements.json()
    assert body["product"]["code"] == "RPT-SKU-1"
    assert body["total"] == 1
    assert body["rows"][0]["type"] == "OUT"
    assert body["rows"][0]["quantity"] == 1
    assert body["rows"][0]["unit_price"] == 20


def test_report_center_audit_export_is_super_admin_only(client, session):
    """审计报表和 all 导出不能让普通 admin 旁路。"""
    _seed_reports(session)

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="admin", role="admin", permissions=["*"]
    )
    try:
        assert client.get("/api/reports/center/audit").status_code == 403
        assert client.get("/api/export/reportes?section=audit&format=csv").status_code == 403

        res = client.get("/api/export/reportes?section=all&format=xlsx&lang=en")
        assert res.status_code == 200
        path = "/tmp/test_report_admin_all_without_audit.xlsx"
        with open(path, "wb") as fh:
            fh.write(res.content)
        wb = load_workbook(path)
        assert all("Audit" not in name for name in wb.sheetnames)
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )


def test_report_center_low_stock_excludes_sold_out(client, session):
    session.add_all([
        Product(code="LS-1", name="Bajo stock", stock=2, min_stock=5, price=10, cost_price=5),
        Product(code="LS-2", name="Sobre linea propia", stock=8, min_stock=10, price=10, cost_price=5),
        Product(code="LS-3", name="Agotado", stock=0, min_stock=10, price=10, cost_price=5),
        Product(code="LS-4", name="Normal", stock=20, min_stock=5, price=10, cost_price=5),
    ])
    session.commit()
    res = client.get("/api/reports/center/summary?start_date=2026-11-01&end_date=2026-11-30&lang=es")
    assert res.status_code == 200
    assert res.json()["summary"]["low_stock"] == 2


def test_financial_daily_rejects_range_over_366_days(client):
    res = client.get(
        "/api/reports/center/financial-daily?start_date=2025-01-01&end_date=2026-01-03"
    )
    assert res.status_code == 400
    assert "366" in res.json()["detail"]


def test_report_export_all_time_includes_historical_orders(client, session):
    _seed_reports(session)
    session.add(
        Order(
            order_no="RPT-OLD-ALLTIME",
            client_name="Cliente antiguo",
            operator="RPT",
            base_amount_usd=50,
            tax_amount_usd=8,
            total_usd=58,
            total_bs=52200,
            bcv_rate=900,
            payment_method="CASH_USD",
            status="COMPLETED",
            payment_status="PAID",
            paid_amount_usd=58,
            paid_at_sale_usd=58,
            created_at=datetime(2024, 1, 15, 10, 0),
        )
    )
    session.commit()

    default_res = client.get("/api/export/reportes?section=sales&format=csv")
    assert default_res.status_code == 200
    assert "RPT-OLD-ALLTIME" not in default_res.text

    all_time_res = client.get(
        "/api/export/reportes?section=sales&format=csv&all_time=true"
    )
    assert all_time_res.status_code == 200
    assert "RPT-OLD-ALLTIME" in all_time_res.text

    summary_res = client.get(
        "/api/export/reportes?section=summary&format=xlsx&lang=zh&all_time=true"
    )
    assert summary_res.status_code == 200
    assert "spreadsheetml" in summary_res.headers["content-type"]
