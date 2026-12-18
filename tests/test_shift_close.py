"""Cierre de caja：日结汇总字段 + Cierre Z 的 A4 单据。"""

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import CashRegisterSession


def test_daily_close_summary_has_tax_and_ticket_count(client: TestClient):
    res = client.get("/api/reports/daily-close?date=2026-11-20")
    assert res.status_code == 200, res.text
    summary = res.json()["summary"]
    for key in ("total_iva_usd", "total_igtf_usd", "ticket_count"):
        assert key in summary, f"缺少 {key}"
        assert isinstance(summary[key], (int, float))


def test_shift_close_pdf_is_a4_acta(client: TestClient, session: Session):
    record = CashRegisterSession(
        closed_at="2026-11-20 18:30",
        operator="admin",
        bcv_rate_snapshot=900.0,
        system_cash_usd=100.0,
        actual_cash_usd=95.0,
        system_cash_bs=45000.0,
        actual_cash_bs=45000.0,
        system_card_pos=9000.0,
        actual_card_pos=9000.0,
        total_revenue_usd=500.0,
        notes="Faltante autorizado por gerente",
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    res = client.get(f"/api/pos/shift-records/{record.id}/pdf")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/pdf"

    import fitz

    doc = fitz.open(stream=res.content, filetype="pdf")
    text = doc[0].get_text()
    assert "ACTA DE CIERRE DE CAJA" in text
    assert "Diferencia" in text
    assert "Faltante autorizado por gerente" in text
    assert "$" not in text


def test_shift_close_pdf_unknown_id_404(client: TestClient):
    res = client.get("/api/pos/shift-records/999999/pdf")
    assert res.status_code == 404

def _order(**kw):
    from datetime import datetime

    from app.models import Order

    defaults = dict(
        order_no="TK-TEST-0001",
        client_name="Cliente Test",
        operator="admin",
        base_amount_usd=100.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=100.0,
        total_bs=90000.0,
        bcv_rate=900.0,
        payment_method="Cash_USD",
        status="COMPLETED",
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
        created_at=datetime(2026, 11, 20, 10, 0),
    )
    defaults.update(kw)
    return Order(**defaults)


def test_drawer_follows_real_splits(client: TestClient, session: Session):
    session.add(
        _order(
            payment_method="Pago_Mixto",
            payment_splits='{"cashUsd": 30, "cashBs": 9000, "cardPos": 0, "pagoMovil": 0}',
            total_usd=40.0,
            paid_at_sale_usd=40.0,
        )
    )
    session.commit()
    drawer = client.get("/api/reports/daily-close?date=2026-11-20").json()["expected_cash_drawer"]
    assert drawer["cashUsd"] == 30.0
    assert drawer["cashBs"] == 9000.0


def test_legacy_order_infers_channel_from_payment_method(
    client: TestClient, session: Session
):
    """旧数据没有 splits，按支付方式 + 实收金额推断，不按订单总额。"""
    session.add(
        _order(
            payment_method="Cash_BS",
            payment_splits=None,
            total_usd=50.0,
            total_bs=45000.0,
            paid_at_sale_usd=50.0,
            paid_amount_usd=50.0,
        )
    )
    session.add(
        _order(
            order_no="TK-TEST-0002",
            payment_method="Zelle",
            payment_splits=None,
            total_usd=25.0,
            paid_at_sale_usd=25.0,
        )
    )
    session.commit()
    drawer = client.get("/api/reports/daily-close?date=2026-11-20").json()["expected_cash_drawer"]
    assert drawer["cashBs"] == 45000.0
    assert drawer["zelle"] == 25.0


def test_credit_order_does_not_inflate_drawer(client: TestClient, session: Session):
    """整单赊销（实收 0、拆分全 0）不得让现金箱凭空多钱。"""
    session.add(
        _order(
            payment_method="Pago_Mixto",
            payment_splits='{"cashUsd": 0, "cashBs": 0, "cardPos": 0, "pagoMovil": 0}',
            paid_at_sale_usd=0.0,
            paid_amount_usd=0.0,
            payment_status="CREDIT",
        )
    )
    session.commit()
    drawer = client.get("/api/reports/daily-close?date=2026-11-20").json()["expected_cash_drawer"]
    assert drawer["cashUsd"] == 0.0
    assert drawer["other"] == 0.0
    assert drawer["cashBs"] == 0.0

