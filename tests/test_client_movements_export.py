"""客户收款流水导出：三语表头/类型/状态、全量筛选、三格式、权限与审计。"""

import io
from datetime import date, datetime

from openpyxl import load_workbook
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    AuditLog,
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
)


def _seed(engine):
    with Session(engine) as session:
        client = Client(name="AUTO REPUESTOS ELIAS", client_code="C-001", debt=52.2)
        session.add(client)
        session.commit()
        session.refresh(client)

        older = Order(
            order_no="FAC-0001",
            client_id=client.id,
            client_name=client.name,
            operator="qa",
            payment_method="Cash_USD",
            bcv_rate=930.0,
            total_usd=27.9,
            total_bs=25947.0,
            paid_amount_usd=0.0,
            paid_at_sale_usd=0.0,
            payment_status="UNPAID",
            status="COMPLETED",
            created_at=datetime(2026, 11, 1, 14, 0),
        )
        newer = Order(
            order_no="FAC-0002",
            client_id=client.id,
            client_name=client.name,
            operator="qa",
            payment_method="Cash_USD",
            bcv_rate=932.0,
            total_usd=25.0,
            total_bs=23300.0,
            paid_amount_usd=10.7,
            paid_at_sale_usd=0.0,
            payment_status="PARTIAL",
            status="COMPLETED",
            created_at=datetime(2026, 11, 10, 9, 30),
        )
        session.add(older)
        session.add(newer)
        session.commit()
        session.refresh(newer)

        payment = ClientPaymentRecord(
            client_id=client.id,
            client_name=client.name,
            amount_usd=10.7,
            payment_method="CASH_BS",
            reference_no="REC-77",
            operator="maria",
            bcv_rate=930.0,
            original_currency="BS",
            original_amount=9951.0,
            timestamp=datetime(2026, 11, 12, 16, 0),
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)

        session.add(
            ClientPaymentAllocation(
                payment_id=payment.id,
                order_id=newer.id,
                amount_usd=10.7,
                effective_date=date(2026, 11, 12),
            )
        )
        session.commit()


def _seed_voided_payment(engine) -> None:
    with Session(engine) as session:
        client = Client(name="CLIENTE ANULADO", client_code="C-VOID", debt=0.0)
        session.add(client)
        session.commit()
        session.refresh(client)
        payment = ClientPaymentRecord(
            client_id=client.id,
            client_name=client.name,
            amount_usd=100.0,
            payment_method="CASH_USD",
            reference_no="REC-VOID-9",
            operator="maria",
            bcv_rate=930.0,
            original_currency="USD",
            original_amount=100.0,
            change_usd=5.0,
            notes="cobro de prueba",
            timestamp=datetime(2026, 11, 15, 10, 0),
            voided_at=datetime(2026, 11, 16, 8, 30),
            voided_by="admin",
            void_reason="cobro duplicado",
        )
        session.add(payment)
        session.commit()


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def _admin() -> Actor:
    return Actor(username="admin", role="admin", permissions=["*"])


def test_client_movements_export_csv_zh_is_localized_and_complete(
    concurrent_client, concurrent_engine
):
    _seed(concurrent_engine)
    _act_as(Actor(username="fin", role="finance", permissions=["financial:view"]))
    res = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "csv", "lang": "zh"},
    )
    assert res.status_code == 200, res.text
    assert "TOS_ClientMovements_" in res.headers["content-disposition"]
    assert "_ZH.csv" in res.headers["content-disposition"]
    body = res.content.decode("utf-8-sig")
    for expected in [
        "客户",
        "类型",
        "状态",
        "单据",
        "赊账开票",
        "收款",
        "有效",
        "FAC-0001",
        "FAC-0002",
        "REC-77",
        "CASH_BS",
        "AUTO REPUESTOS ELIAS",
        "FAC-0002: 10.70",
    ]:
        assert expected in body, expected


def test_client_movements_export_uses_filters_and_lang(
    concurrent_client, concurrent_engine
):
    _seed(concurrent_engine)
    _act_as(_admin())
    res = concurrent_client.get(
        "/api/export/client-movements",
        params={
            "format": "csv",
            "lang": "en",
            "method": "CASH_BS",
            "date_from": "2026-11-01",
            "date_to": "2026-11-30",
        },
    )
    assert res.status_code == 200
    body = res.content.decode("utf-8-sig")
    assert "Collection" in body
    assert "Active" in body
    assert "REC-77" in body
    assert "FAC-0001" not in body
    assert ",FAC-0002," not in body
    assert "Date,Client,Type" in body

    es = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "csv", "lang": "es", "q": "FAC-0001"},
    )
    assert es.status_code == 200
    es_body = es.content.decode("utf-8-sig")
    assert "Factura fiada" in es_body
    assert "FAC-0001" in es_body


def test_client_movements_export_voided_payment_details(
    concurrent_client, concurrent_engine
):
    _seed_voided_payment(concurrent_engine)
    _act_as(_admin())
    res = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "csv", "lang": "en"},
    )
    assert res.status_code == 200
    body = res.content.decode("utf-8-sig")
    assert "Voided" in body
    assert "REC-VOID-9" in body
    assert "-95.0" in body
    assert "cobro duplicado" in body
    assert "admin" in body


def test_client_movements_export_xlsx_and_pdf(concurrent_client, concurrent_engine):
    _seed(concurrent_engine)
    _act_as(_admin())
    xlsx = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "xlsx", "lang": "en"},
    )
    assert xlsx.status_code == 200
    assert "TOS_ClientMovements_" in xlsx.headers["content-disposition"]
    assert "_EN.xlsx" in xlsx.headers["content-disposition"]
    wb = load_workbook(io.BytesIO(xlsx.content))
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][0] == "Date"
    assert rows[0][1] == "Client"
    assert rows[0][2] == "Type"
    assert rows[0][3] == "Status"
    assert any("Credit invoice" in row for row in rows[1:])
    assert any("Collection" in row for row in rows[1:])
    assert wb.sheetnames[-1] == "Summary"
    summary_rows = list(wb["Summary"].iter_rows(values_only=True))
    assert any(r[0] == "Movements" and r[1] == 3 for r in summary_rows)

    pdf = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "pdf", "lang": "zh"},
    )
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF-")
    assert "TOS_ClientMovements_" in pdf.headers["content-disposition"]
    assert "_ZH.pdf" in pdf.headers["content-disposition"]


def test_client_movements_export_requires_permission_and_audits(
    concurrent_client, concurrent_engine
):
    _seed(concurrent_engine)
    _act_as(Actor(username="viewer", role="viewer", permissions=["parts:view"]))
    denied = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "csv", "lang": "es"},
    )
    assert denied.status_code == 403

    _act_as(_admin())
    ok = concurrent_client.get(
        "/api/export/client-movements",
        params={"format": "csv", "lang": "es"},
    )
    assert ok.status_code == 200

    with Session(concurrent_engine) as check:
        logs = check.exec(
            select(AuditLog).where(AuditLog.action == "EXPORT_CLIENT_MOVEMENTS")
        ).all()
        assert len(logs) == 1
        assert "3 movimientos" in logs[0].details

    bad = concurrent_client.get(
        "/api/export/client-movements",
        params={"date_from": "2026-13-40"},
    )
    assert bad.status_code == 400
    assert "fecha" in bad.json()["detail"].lower()