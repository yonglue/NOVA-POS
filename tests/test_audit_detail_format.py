"""审计详情结构化模板 + 委内瑞拉金额格式。"""

import json

from sqlmodel import Session, select

from app.models import AuditLog
from app.services.audit import AuditDetail, audit_detail, log_action
from app.utils.formatting import format_money_ve


def test_format_money_ve_venezuelan_style():
    assert format_money_ve(1234.5) == "1.234,50"
    assert format_money_ve(100) == "100,00"
    assert format_money_ve(-1234.5) == "-1.234,50"
    assert format_money_ve(1234.5, plus_sign=True) == "+1.234,50"
    assert format_money_ve(None) == "0,00"
    assert format_money_ve("bad") == "0,00"
    assert format_money_ve(1234567.891) == "1.234.567,89"


def test_log_action_persists_structured_detail(session: Session):
    log_action(
        session,
        "tester",
        "admin",
        "TEST_ACTION",
        audit_detail(
            "Cobro anulado: ${v}; motivo: {reason}",
            v=format_money_ve(1234.5),
            reason="Error de caja",
        ),
    )
    row = session.exec(select(AuditLog)).one()
    assert row.details == "Cobro anulado: $1.234,50; motivo: Error de caja"
    assert row.detail_template == "Cobro anulado: ${v}; motivo: {reason}"
    assert json.loads(row.detail_params_json) == {"v": "1.234,50", "reason": "Error de caja"}


def test_log_action_plain_string_keeps_legacy_columns_null(session: Session):
    log_action(session, "tester", "admin", "LEGACY_ACTION", "texto plano")
    row = session.exec(select(AuditLog)).one()
    assert row.details == "texto plano"
    assert row.detail_template is None
    assert row.detail_params_json is None


def test_audit_detail_render_es_falls_back_to_template_on_missing_param():
    detail = AuditDetail("Hola {missing}", {})
    assert detail.render_es() == "Hola {missing}"
    detail2 = AuditDetail("Hola {missing}", {"other": "x"})
    assert detail2.render_es() == "Hola {missing}"