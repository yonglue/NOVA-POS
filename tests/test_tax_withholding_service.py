"""PR7-A 代扣凭证：手工、CSV/XLSX、外部骨架与幂等。"""

import io
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import Workbook
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.fiscal.models import TaxWithholdingRecord
from app.services.tax_withholding_service import (
    CHANNEL_IMPORT,
    CHANNEL_INTEGRATION,
    WithholdingError,
    import_withholdings,
    parse_withholding_file,
    record_withholding,
)


def _payload(**overrides):
    data = {
        "direction": "PURCHASES",
        "agent_rif": "J-12345678-9",
        "agent_name": "NOVA POS C.A.",
        "subject_rif": "J-98765432-1",
        "subject_name": "Proveedor Uno",
        "base_bs": "1600,00",
        "iva_bs": "160,00",
        "retencion_pct": "75",
        "certificate_no": "RET-2026-0001",
        "certificate_date": "08/12/2026",
        "period_start": "2026-12-01",
        "period_end": "2026-12-31",
        "status": "RECIBIDO",
    }
    data.update(overrides)
    return data


def test_manual_create_is_idempotent_and_conflicts_are_rejected(session: Session):
    first = record_withholding(session, _payload(), actor="tester")
    session.commit()
    assert first.created
    assert first.record.retencion_pct == Decimal("75.0000")
    assert first.record.retencion_bs == Decimal("120.00")
    assert first.record.status == "RECEIVED"

    second = record_withholding(
        session, _payload(status="EMITIDO"), actor="tester"
    )
    session.commit()
    assert not second.created
    assert second.record.id == first.record.id
    assert second.record.status == "ISSUED"
    assert len(session.exec(select(TaxWithholdingRecord)).all()) == 1

    with pytest.raises(WithholdingError) as exc:
        record_withholding(
            session,
            _payload(iva_bs="161,00", retencion_bs="120,00"),
            actor="tester",
        )
    assert exc.value.code == "WITHHOLDING_AMOUNT_MISMATCH"


def test_integration_requires_external_id_and_uses_it_for_idempotency(
    session: Session,
):
    with pytest.raises(WithholdingError) as exc:
        record_withholding(
            session,
            _payload(certificate_no="RET-EXT-1"),
            actor="adapter",
            source_channel=CHANNEL_INTEGRATION,
        )
    assert exc.value.code == "WITHHOLDING_EXTERNAL_ID_MISSING"

    first = record_withholding(
        session,
        _payload(certificate_no="RET-EXT-1", external_id="EXT-1"),
        actor="adapter",
        source_channel=CHANNEL_INTEGRATION,
    )
    session.commit()
    assert first.created
    assert first.record.source_channel == "INTEGRATION"
    assert first.record.external_id == "EXT-1"

    second = record_withholding(
        session,
        _payload(certificate_no="RET-EXT-1", external_id="EXT-1"),
        actor="adapter",
        source_channel=CHANNEL_INTEGRATION,
    )
    session.commit()
    assert not second.created
    assert len(session.exec(select(TaxWithholdingRecord)).all()) == 1

    with pytest.raises(WithholdingError) as exc:
        record_withholding(
            session,
            _payload(certificate_no="RET-EXT-2", external_id="EXT-1"),
            actor="adapter",
            source_channel=CHANNEL_INTEGRATION,
        )
    assert exc.value.code == "WITHHOLDING_CONFLICT"


def test_csv_import_spanish_headers_and_duplicate_rows(session: Session):
    content = (
        "Comprobante;RIF Agente;RIF Sujeto;Base;IVA;Retención %;Retención Bs;"
        "Fecha;Periodo desde;Periodo hasta;Estado;Dirección\n"
        "RET-CSV-1;J-12345678-9;J-98765432-1;1.600,00;160,00;0,75;120,00;"
        "08/12/2026;01/12/2026;31/12/2026;RECIBIDO;COMPRA\n"
        "RET-CSV-1;J-12345678-9;J-98765432-1;1.600,00;160,00;0,75;120,00;"
        "08/12/2026;01/12/2026;31/12/2026;RECIBIDO;COMPRA\n"
    ).encode("utf-8")

    rows = parse_withholding_file(content, "retenciones.csv")
    result = import_withholdings(session, rows, actor="importer")
    session.commit()
    assert result["status"] == "ok"
    assert result["created"] == 1
    assert result["skipped"] == 1
    assert result["warnings"]

    record = session.exec(select(TaxWithholdingRecord)).one()
    assert record.source_channel == CHANNEL_IMPORT
    assert record.direction == "PURCHASES"
    assert record.certificate_no == "RET-CSV-1"
    assert record.retencion_pct == Decimal("75.0000")
    assert record.retencion_bs == Decimal("120.00")
    assert record.certificate_date == date(2026, 12, 8)


def test_invalid_csv_row_does_not_write_anything(session: Session):
    content = (
        "Comprobante;RIF Agente;RIF Sujeto;Base;IVA;Retención %;"
        "Periodo desde;Periodo hasta\n"
        "RET-BAD-1;NO-RIF;J-98765432-1;100,00;16,00;75;"
        "01/12/2026;31/12/2026\n"
    ).encode("utf-8")
    rows = parse_withholding_file(content, "bad.csv", default_direction="PURCHASES")
    result = import_withholdings(session, rows, actor="importer")
    assert result["status"] == "error"
    assert result["created"] == 0
    assert result["errors"][0]["code"] == "WITHHOLDING_RIF_INVALID"
    assert session.exec(select(TaxWithholdingRecord)).all() == []


def test_xlsx_parse_reads_spanish_amounts_and_dates():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Comprobante", "RIF Agente", "RIF Sujeto", "Base", "IVA", "Retención %", "Periodo desde", "Periodo hasta"])
    sheet.append(["RET-XLSX-1", "J-12345678-9", "J-98765432-1", "1.600,00", "160,00", 0.75, "01/12/2026", "31/12/2026"])
    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()

    rows = parse_withholding_file(buffer.getvalue(), "retenciones.xlsx")
    assert rows[0]["certificate_no"] == "RET-XLSX-1"
    assert rows[0]["base_bs"] == "1.600,00"
    assert rows[0]["retencion_pct"] == 0.75
    assert rows[0]["period_start"] == "01/12/2026"


def test_parse_legacy_xls_file():
    import xlwt

    workbook = xlwt.Workbook()
    sheet = workbook.add_sheet("Retenciones")
    headers = [
        "Comprobante",
        "RIF Agente",
        "RIF Sujeto",
        "Base",
        "IVA",
        "Retención %",
        "Retención Bs",
        "Fecha",
        "Periodo desde",
        "Periodo hasta",
        "Estado",
        "Dirección",
    ]
    for column, value in enumerate(headers):
        sheet.write(0, column, value)
    values = [
        "RET-XLS-1",
        "J-12345678-9",
        "J-98765432-1",
        1600,
        160,
        75,
        120,
        "08/12/2026",
        "01/12/2026",
        "31/12/2026",
        "RECIBIDO",
        "COMPRA",
    ]
    for column, value in enumerate(values):
        sheet.write(1, column, value)
    buffer = io.BytesIO()
    workbook.save(buffer)

    rows = parse_withholding_file(buffer.getvalue(), "retenciones.xls")
    assert len(rows) == 1
    assert rows[0]["certificate_no"] == "RET-XLS-1"
    assert rows[0]["direction"] in {"COMPRA", "PURCHASES"}


def test_external_id_unique_index_is_declared(session: Session):
    from sqlalchemy import inspect

    indexes = {
        item["name"]: item
        for item in inspect(session.get_bind()).get_indexes("tax_withholding_record")
    }
    index = indexes["uq_tax_withholding_channel_external"]
    assert index["unique"]
    assert index["column_names"] == ["source_channel", "external_id"]


def test_external_id_unique_index_is_enforced(session: Session):
    def row(certificate_no: str) -> TaxWithholdingRecord:
        return TaxWithholdingRecord(
            direction="PURCHASES",
            source_type="EXTERNAL",
            agent_rif="J-12345678-9",
            subject_rif="J-98765432-1",
            certificate_no=certificate_no,
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
            source_channel=CHANNEL_INTEGRATION,
            external_id="EXT-DUP-1",
        )

    session.add(row("RET-DUP-1"))
    session.commit()
    session.add(row("RET-DUP-2"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    assert len(session.exec(select(TaxWithholdingRecord)).all()) == 1
