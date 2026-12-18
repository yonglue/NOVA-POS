from datetime import date, datetime

from openpyxl import load_workbook
from sqlmodel import select

from app.deps import Actor, get_current_actor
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
        oem="RPT-OEM-1",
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
            oem=product.oem,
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
        "inventory": "RPT-OEM-1",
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
    assert wb["销售台账"]["A2"].value == "2026-11-18"


def test_report_summary_pdf(client, session):
    _seed_reports(session)

    res = client.get(
        "/api/export/reportes?section=summary&format=pdf&lang=zh"
        "&start_date=2026-11-01&end_date=2026-11-30"
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF")


def test_sales_subreport_catalog(client, session):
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
    assert wb[wb.sheetnames[0]]["C2"].value == "RPT-OEM-1"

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
            oem="RPT-OEM-2",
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
            oem="RPT-OEM-REF",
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
            oem="RPT-OEM-PAGE",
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


def test_sales_book_invoices_credit_notes_and_exports(client, session):
    _seed_reports(session)
    order = session.exec(select(Order).where(Order.order_no == "RPT-ORDER-1")).one()
    session.add(
        OrderRefundRecord(
            order_id=order.id,
            client_id=order.client_id,
            refund_amount_usd=58,
            returned_paid_usd=58,
            reversed_debt_usd=0,
            created_by="RPT",
            created_at=datetime(2026, 11, 18, 12, 0),
        )
    )
    session.commit()

    data = client.get(
        "/api/reports/center/sales_book?start_date=2026-11-18&end_date=2026-11-18&lang=es"
    ).json()
    assert data["total"] == 2
    invoice = next(row for row in data["rows"] if row["order_no"] == "RPT-ORDER-1")
    credit = next(row for row in data["rows"] if row["order_no"] == "NC-RPT-ORDER-1")
    assert invoice["client_rif"] == "J-12345678-9"
    assert invoice["base_amount_usd"] == 100
    assert invoice["tax_amount_usd"] == 16
    assert invoice["total_usd"] == 116
    assert credit["base_amount_usd"] == -50
    assert credit["tax_amount_usd"] == -8
    assert credit["total_usd"] == -58
    assert data["totals"]["base_amount_usd"] == 50
    assert data["totals"]["tax_amount_usd"] == 8
    assert data["totals"]["total_usd"] == 58
    assert data["summary"]["invoice_count"] == 1
    assert data["summary"]["credit_note_count"] == 1

    xlsx = client.get(
        "/api/export/reportes?section=sales_book&format=xlsx&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"

    pdf = client.get(
        "/api/export/reportes?section=sales_book&format=pdf&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"


def test_sales_book_pdf_renders_all_rows_past_200(client, session):
    """PDF 明细不能静默截断在 200 行；跨页后最后一行仍须存在。"""
    import fitz

    for i in range(1, 202):
        session.add(
            Order(
                order_no=f"MASS-{i:03d}",
                client_name="Consumidor final",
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
                created_at=datetime(2026, 11, 20, 10, 0),
            )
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


def test_purchase_book_includes_iva_and_supplier_rif(client, session):
    _seed_reports(session)
    supplier = session.exec(select(Supplier).where(Supplier.name == "RPT Proveedor")).one()
    supplier.rif_or_cedula = "J-12345678-9"
    session.add(supplier)
    session.add(
        PurchaseOrder(
            po_no="RPT-PO-TAX",
            supplier_id=supplier.id,
            status="RECEIVED",
            base_amount_usd=100,
            iva_amount_usd=16,
            igtf_amount_usd=4,
            total_amount_usd=120,
            received_amount_usd=120,
            paid_amount_usd=0,
            payment_status="UNPAID",
            payment_terms_days=15,
            supplier_invoice_no="FAC-RPT-1",
            items_json="[]",
            bcv_rate=36.5,
            created_at=datetime(2026, 11, 18, 15, 0),
        )
    )
    session.commit()

    data = client.get(
        "/api/reports/center/purchases_book?start_date=2026-11-18&end_date=2026-11-18&lang=es"
    ).json()
    row = next(item for item in data["rows"] if item["po_no"] == "RPT-PO-TAX")
    assert row["invoice_no"] == "FAC-RPT-1"
    assert row["supplier_rif"] == "J-12345678-9"
    assert row["base_amount_usd"] == 100
    assert row["iva_amount_usd"] == 16
    assert row["igtf_amount_usd"] == 4
    assert row["total_amount_usd"] == 120
    assert row["total_amount_bs"] == 4380
    assert data["total"] == 2
    assert data["totals"]["iva_amount_usd"] == 16
    assert data["totals"]["igtf_amount_usd"] == 4

    xlsx = client.get(
        "/api/export/reportes?section=purchases_book&format=xlsx&lang=es"
        "&start_date=2026-11-18&end_date=2026-11-18"
    )
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"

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
    assert "4,380.00" in text


def test_purchase_book_excludes_pending_and_uninvoiced(client, session):
    """Libro de Compras 只认已收货且有供应商发票号的单据。"""
    _seed_reports(session)
    supplier = session.exec(select(Supplier).where(Supplier.name == "RPT Proveedor")).one()
    session.add(
        PurchaseOrder(
            po_no="RPT-PO-PENDING",
            supplier_id=supplier.id,
            status="PENDING",
            base_amount_usd=50,
            iva_amount_usd=8,
            total_amount_usd=58,
            received_amount_usd=0,
            paid_amount_usd=0,
            payment_status="UNPAID",
            supplier_invoice_no="FAC-PENDING",
            items_json="[]",
            bcv_rate=36.5,
            created_at=datetime(2026, 11, 18, 16, 0),
        )
    )
    session.add(
        PurchaseOrder(
            po_no="RPT-PO-NOINV",
            supplier_id=supplier.id,
            status="RECEIVED",
            base_amount_usd=50,
            iva_amount_usd=8,
            total_amount_usd=58,
            received_amount_usd=58,
            paid_amount_usd=0,
            payment_status="UNPAID",
            supplier_invoice_no=None,
            items_json="[]",
            bcv_rate=36.5,
            created_at=datetime(2026, 11, 18, 17, 0),
        )
    )
    session.commit()

    data = client.get(
        "/api/reports/center/purchases_book?start_date=2026-11-18&end_date=2026-11-18&lang=es"
    ).json()
    assert data["total"] == 1
    assert {row["po_no"] for row in data["rows"]} == {"RPT-PO-1"}

    vat = client.get(
        "/api/reports/center/vat_summary?start_date=2026-11-01&end_date=2026-11-30&lang=es"
    ).json()
    assert vat["summary"]["purchase_document_count"] == 1
    assert vat["totals"]["purchases_iva_usd"] == 0


def test_vat_summary_by_month_and_exports(client, session):
    _seed_reports(session)
    supplier = session.exec(select(Supplier).where(Supplier.name == "RPT Proveedor")).one()
    session.add(
        PurchaseOrder(
            po_no="RPT-PO-VAT",
            supplier_id=supplier.id,
            status="RECEIVED",
            base_amount_usd=100,
            iva_amount_usd=16,
            igtf_amount_usd=4,
            total_amount_usd=120,
            received_amount_usd=120,
            paid_amount_usd=0,
            payment_status="UNPAID",
            supplier_invoice_no="FAC-VAT-1",
            items_json="[]",
            bcv_rate=36.5,
            created_at=datetime(2026, 11, 18, 16, 0),
        )
    )
    session.commit()

    params = "start_date=2026-11-01&end_date=2026-11-30&lang=zh"
    data = client.get(f"/api/reports/center/vat_summary?{params}").json()
    assert data["total"] == 1
    row = data["rows"][0]
    assert row["month"] == "2026-11"
    assert row["sales_base_usd"] == 100
    assert row["sales_iva_usd"] == 16
    assert row["sales_igtf_usd"] == 0
    assert row["purchases_base_usd"] == 200
    assert row["purchases_iva_usd"] == 16
    assert row["purchases_igtf_usd"] == 4
    assert row["sales_iva_bs"] == 14400
    assert row["purchases_iva_bs"] == 584
    assert data["totals"]["sales_iva_usd"] == 16
    assert data["totals"]["purchases_iva_usd"] == 16
    assert data["summary"]["month_count"] == 1
    assert data["summary"]["sales_document_count"] == 1
    assert data["summary"]["purchase_document_count"] == 2
    assert "采购 IVA" in data["scope_note"]
    assert "IGTF" in data["scope_note"]

    xlsx = client.get(f"/api/export/reportes?section=vat_summary&format=xlsx&{params}")
    assert xlsx.status_code == 200
    path = "/tmp/test_vat_summary.xlsx"
    with open(path, "wb") as fh:
        fh.write(xlsx.content)
    wb = load_workbook(path)
    ws = wb.active
    assert ws["A2"].value == "2026-11"
    assert ws["C2"].value == 16
    assert ws["F2"].value == 16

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
        part_oem="RPT-OEM-1",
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
    assert body["product"]["oem"] == "RPT-OEM-1"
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
        Product(oem="LS-1", name="Bajo stock", stock=2, min_stock=5, price=10, cost_price=5),
        Product(oem="LS-2", name="Sobre linea propia", stock=8, min_stock=10, price=10, cost_price=5),
        Product(oem="LS-3", name="Agotado", stock=0, min_stock=10, price=10, cost_price=5),
        Product(oem="LS-4", name="Normal", stock=20, min_stock=5, price=10, cost_price=5),
    ])
    session.commit()
    res = client.get("/api/reports/center/summary?start_date=2026-11-01&end_date=2026-11-30&lang=es")
    assert res.status_code == 200
    assert res.json()["summary"]["low_stock"] == 2
