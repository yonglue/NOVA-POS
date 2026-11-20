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


def test_shift_close_pdf_unknown_id_404(client: TestClient):
    res = client.get("/api/pos/shift-records/999999/pdf")
    assert res.status_code == 404
