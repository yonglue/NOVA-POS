"""Contabilidad API：身份/期间、生成、Z 对账锁版、重出和 IVA 汇总。"""

from datetime import datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.fiscal.models import FiscalDocument, FiscalTerminal


def _profile(client: TestClient, *, taxpayer_type: str = "ORDINARY") -> dict:
    response = client.put(
        "/api/accounting/tax-profile",
        json={
            "legal_name": "NOVA DEMO, C.A.",
            "rif": "J-12345678-9",
            "taxpayer_type": taxpayer_type,
            "period_frequency": "MONTHLY",
            "tax_start_date": "2026-01-01",
            "default_aliquot": 16,
            "status": "ACTIVE",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["profile"]


def _invoice(session: Session, *, invoice_no: str = "F-API-1") -> FiscalDocument:
    terminal = FiscalTerminal(code="T-API-01", name="Caja API")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    doc = FiscalDocument(
        terminal_id=terminal.id,
        document_type="INVOICE",
        status="ISSUED",
        idempotency_key=f"test-api-{invoice_no}",
        fiscal_invoice_no=invoice_no,
        fiscal_control_no=f"C-{invoice_no}",
        fiscal_issued_at=datetime(2026, 6, 5, 10, 0),
        client_name="Cliente API",
        client_rif="V-12345678-9",
        client_tax_agent_type="NONE",
        bcv_rate=Decimal("36.5000"),
        base_total_bs=Decimal("100.00"),
        tax_total_bs=Decimal("16.00"),
        total_bs=Decimal("116.00"),
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


def test_tax_profile_and_periods_api(client: TestClient):
    empty = client.get("/api/accounting/tax-profile")
    assert empty.status_code == 200
    assert empty.json()["profile"] is None

    profile = _profile(client)
    assert profile["period_frequency"] == "MONTHLY"

    periods = client.get("/api/accounting/tax-periods?reference=2026-03-15&count=18")
    assert periods.status_code == 200, periods.text
    payload = periods.json()
    labels = [item["label"] for item in payload["periods"]]
    assert labels[:3] == ["2026-03", "2026-02", "2026-01"]
    assert payload["periods"][0]["period_start"] == "2026-03-01"
    assert payload["periods"][0]["period_end"] == "2026-03-31"


def test_generate_lock_with_z_and_reissue(client: TestClient, session: Session):
    _profile(client)
    _invoice(session)

    created = client.post(
        "/api/accounting/tax-books",
        json={
            "book": "SALES",
            "period_start": "2026-06-01",
            "period_end": "2026-06-30",
        },
    )
    assert created.status_code == 200, created.text
    detail = created.json()
    run_id = detail["run"]["id"]
    assert detail["run"]["status"] == "DRAFT"
    assert detail["run"]["total_bs"] == 116.0
    assert detail["entries"][0]["doc_no"] == "F-API-1"
    assert detail["entries"][0]["source_date"] == "2026-06-05"
    assert detail["reconciliation"]["status"] == "NO_Z_REPORT"

    blocked = client.post(
        f"/api/accounting/tax-books/{run_id}/lock", json={}
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "Z_RECONCILIATION_FAILED"

    z = client.post(
        "/api/accounting/z-reports",
        json={
            "z_no": "Z-API-1",
            "business_date": "2026-06-30T23:00:00",
            "terminal_code": "T-API-01",
            "invoice_count": 1,
            "base_bs": 100,
            "tax_bs": 16,
            "total_bs": 116,
            "erp_total_bs": 116,
            "status": "CLOSED",
        },
    )
    assert z.status_code == 200, z.text
    assert z.json()["report"]["z_no"] == "Z-API-1"

    locked = client.post(
        f"/api/accounting/tax-books/{run_id}/lock", json={}
    )
    assert locked.status_code == 200, locked.text
    locked_payload = locked.json()
    assert locked_payload["run"]["status"] == "LOCKED"
    assert locked_payload["run"]["status_flag"] == "OK"
    assert locked_payload["reconciliation"]["status"] == "MATCH"

    reissued = client.post(
        f"/api/accounting/tax-books/{run_id}/reissue",
        json={"reason": "Corrección de datos del cliente"},
    )
    assert reissued.status_code == 200, reissued.text
    new_detail = reissued.json()
    assert new_detail["run"]["status"] == "DRAFT"
    assert new_detail["run"]["version"] == 2
    assert new_detail["run"]["previous_run_id"] == run_id
    assert new_detail["history"][0]["version"] == 2
    assert new_detail["history"][1]["status"] == "REISSUED"


def test_vat_summary_uses_latest_runs(client: TestClient, session: Session):
    _profile(client)
    _invoice(session)
    client.post(
        "/api/accounting/tax-books",
        json={
            "book": "SALES",
            "period_start": "2026-06-01",
            "period_end": "2026-06-30",
        },
    )

    summary = client.get(
        "/api/accounting/vat-summary?period_start=2026-06-01&period_end=2026-06-30"
    )
    assert summary.status_code == 200, summary.text
    data = summary.json()["summary"]
    assert data["sales"]["iva_bs"] == 16.0
    assert data["purchases"]["iva_bs"] == 0.0
    assert data["iva_por_pagar_bs"] == 16.0
    assert data["has_sales"] is True
    assert data["has_purchases"] is False


def test_detail_serializes_voided_internal_list(client: TestClient, session: Session):
    _profile(client)
    doc = _invoice(session, invoice_no="F-VOID-1")
    doc.status = "VOIDED"
    doc.manual_reason = "Anulada por error de cliente"
    session.add(doc)
    session.commit()

    created = client.post(
        "/api/accounting/tax-books",
        json={
            "book": "SALES",
            "period_start": "2026-06-01",
            "period_end": "2026-06-30",
        },
    )
    assert created.status_code == 200, created.text
    detail = created.json()
    assert detail["run"]["is_empty"] is True
    assert detail["run"]["total_bs"] == 0.0
    assert detail["entries"] == []
    assert detail["voided"][0]["doc_no"] == "F-VOID-1"
    assert detail["voided"][0]["total_bs"] == 116.0
    assert detail["voided"][0]["void_reason"] == "Anulada por error de cliente"


def _withholding_payload(**overrides):
    payload = {
        "direction": "PURCHASES",
        "agent_rif": "J-12345678-9",
        "agent_name": "NOVA DEMO, C.A.",
        "subject_rif": "J-98765432-1",
        "subject_name": "Proveedor API",
        "base_bs": 1600,
        "iva_bs": 160,
        "retencion_pct": 75,
        "certificate_no": "RET-API-1",
        "certificate_date": "2026-06-30",
        "period_start": "2026-06-01",
        "period_end": "2026-06-30",
        "status": "RECEIVED",
    }
    payload.update(overrides)
    return payload


def test_withholding_manual_list_and_idempotency(client: TestClient):
    first = client.post("/api/accounting/withholdings", json=_withholding_payload())
    assert first.status_code == 200, first.text
    assert first.json()["created"] is True
    assert first.json()["record"]["retencion_bs"] == 120.0
    assert first.json()["record"]["source_channel"] == "MANUAL"

    second = client.post("/api/accounting/withholdings", json=_withholding_payload())
    assert second.status_code == 200, second.text
    assert second.json()["created"] is False

    listed = client.get(
        "/api/accounting/withholdings?period_start=2026-06-01&period_end=2026-06-30"
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["count"] == 1
    assert listed.json()["items"][0]["certificate_no"] == "RET-API-1"
    assert listed.json()["totals"] == {"purchases": 120.0, "sales": 0.0, "net": 120.0}

    conflict = client.post(
        "/api/accounting/withholdings",
        json=_withholding_payload(base_bs=1601, iva_bs=160, retencion_bs=120),
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "WITHHOLDING_CONFLICT"


def test_withholding_csv_import_and_integration(client: TestClient):
    content = (
        "Comprobante;RIF Agente;RIF Sujeto;Base;IVA;Retención %;"
        "Periodo desde;Periodo hasta;Estado;Dirección\n"
        "RET-CSV-API;J-12345678-9;J-98765432-1;1.600,00;160,00;75;"
        "01/06/2026;30/06/2026;RECIBIDO;COMPRA\n"
    ).encode("utf-8")
    files = {"file": ("retenciones.csv", content, "text/csv")}
    imported = client.post("/api/accounting/withholdings/import", files=files)
    assert imported.status_code == 200, imported.text
    assert imported.json()["status"] == "ok"
    assert imported.json()["created"] == 1

    repeated = client.post("/api/accounting/withholdings/import", files=files)
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["created"] == 0
    assert repeated.json()["skipped"] == 1

    integration_payload = _withholding_payload(
        certificate_no="RET-INT-API",
        external_id="EXT-API-1",
    )
    integrated = client.post(
        "/api/accounting/withholdings/integration",
        json=integration_payload,
    )
    assert integrated.status_code == 200, integrated.text
    assert integrated.json()["created"] is True
    assert integrated.json()["record"]["source_channel"] == "INTEGRATION"

    repeated_integration = client.post(
        "/api/accounting/withholdings/integration",
        json=integration_payload,
    )
    assert repeated_integration.status_code == 200, repeated_integration.text
    assert repeated_integration.json()["created"] is False

    listed = client.get(
        "/api/accounting/withholdings?period_start=2026-06-01&period_end=2026-06-30"
    )
    assert listed.json()["count"] == 2
