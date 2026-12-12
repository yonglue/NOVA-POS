"""Z 报告导入：预览（dry_run）与真正应用分离。"""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.fiscal.models import FiscalTerminal, FiscalZReport
from app.models import AuditLog


CSV_HEADER = (
    "Codigo terminal;Nro. Z;Fecha;Factura desde;Factura hasta;"
    "Cantidad facturas;Base imponible;Exento;IVA;IGTF;Total\n"
)


def _terminal(session: Session, code: str = "T-ZDRY") -> FiscalTerminal:
    terminal = FiscalTerminal(code=code, name="Caja Z")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    return terminal


def _upload(client: TestClient, content: str, *, dry_run: bool):
    return client.post(
        "/api/accounting/z-reports/import",
        files={"file": ("z.csv", content.encode("utf-8"), "text/csv")},
        data={"dry_run": "true" if dry_run else "false"},
    )


def test_dry_run_previews_without_writing(client, session):
    _terminal(session)
    content = CSV_HEADER + "T-ZDRY;0001;06/12/2026 23:59;;;0;50,00;0,00;8,00;0,00;58,00\n"

    response = _upload(client, content, dry_run=True)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "preview"
    assert body["would_create"] == 1
    assert body["created"] == 0
    assert body["reports"] == []
    assert session.exec(select(FiscalZReport)).all() == []
    imports = session.exec(
        select(AuditLog).where(AuditLog.action == "IMPORT_Z_REPORTS")
    ).all()
    assert imports == []


def test_dry_run_reports_bad_rows_without_writing(client, session):
    _terminal(session)
    content = CSV_HEADER + "T-ZDRY;0001;06/12/2026 23:59;;;0;;;;;\n"

    response = _upload(client, content, dry_run=True)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "error"
    assert body["errors"]
    assert session.exec(select(FiscalZReport)).all() == []


def test_preview_then_apply_creates_the_same_rows(client, session):
    _terminal(session)
    content = CSV_HEADER + "T-ZDRY;0001;06/12/2026 23:59;;;0;50,00;0,00;8,00;0,00;58,00\n"

    preview = _upload(client, content, dry_run=True).json()
    assert preview["would_create"] == 1

    applied = _upload(client, content, dry_run=False).json()
    assert applied["status"] == "success"
    assert applied["created"] == 1
    report = session.exec(select(FiscalZReport)).one()
    assert report.z_no == "0001"
    assert report.business_date == datetime(2026, 12, 6, 23, 59)


def test_duplicate_rows_are_rejected_in_preview(client, session):
    _terminal(session)
    row = "T-ZDRY;0001;06/12/2026 23:59;;;0;50,00;0,00;8,00;0,00;58,00\n"
    content = CSV_HEADER + row + row

    body = _upload(client, content, dry_run=True).json()

    assert body["status"] == "error"
    assert body["errors"][0]["code"] == "Z_IMPORT_DUPLICATE_IN_FILE"
    assert session.exec(select(FiscalZReport)).all() == []
