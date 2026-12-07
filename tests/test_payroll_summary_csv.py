"""期间汇总 CSV：每人一行 + 合计行，两套列（VE_LEGAL 双币 / LEGACY 单币）。

现有的导出都是发钱用的（银行 TXT、批次 PDF、逐人 recibo），
这张是给会计对账看"一共多少、谁还没付"。
"""
import csv
import io

from sqlmodel import select

from app.models import Employee


def _seed(client, session, *, count=2, mode=None):
    from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

    if mode == "LEGACY":
        seed_demo_employees(session, count=count)
    else:
        seed_reference_parameters(session, activate=True)
        seed_demo_employees(session, count=count)
    employees = session.exec(select(Employee).order_by(Employee.employee_code)).all()[:count]
    payload = {
        "period_start": "2026-11-01",
        "period_end": "2026-11-21",
        "employee_ids": [employee.id for employee in employees],
        "bcv_rate": 100,
    }
    if mode:
        payload["calculation_mode"] = mode
    res = client.post("/api/payroll/periods", json=payload)
    assert res.status_code == 200, res.text
    return res.json()["id"]


def _rows(res):
    assert res.status_code == 200, res.text
    assert "resumen.csv" in res.headers.get("content-disposition", "")
    return list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))


def test_summary_csv_ve_legal_has_double_currency_columns(client, session):
    pid = _seed(client, session, count=2)
    rows = _rows(client.get(f"/api/payroll/periods/{pid}/summary-csv"))

    header = rows[0]
    assert header[0] == "Código"
    assert "Neto Bs" in header and "Neto USD" in header
    assert "Pendiente Bs" in header and "Pendiente USD" in header

    # 表头 + 2 人 + 合计
    assert len(rows) == 4
    data = rows[1:-1]
    assert len({row[0] for row in data}) == 2

    total = rows[-1]
    assert total[0] == "TOTAL"
    assert "2 empleados" in total[1]

    net_col = header.index("Neto Bs")
    assert abs(float(total[net_col]) - sum(float(row[net_col]) for row in data)) < 0.01


def test_summary_csv_legacy_has_single_currency_columns(client, session):
    pid = _seed(client, session, count=2, mode="LEGACY")
    rows = _rows(client.get(f"/api/payroll/periods/{pid}/summary-csv"))

    header = rows[0]
    assert header[0] == "Código"
    assert "Moneda" in header
    assert "Salario base" in header and "Pendiente" in header
    assert "Neto USD" not in header

    data = rows[1:-1]
    assert len(data) == 2
    total = rows[-1]
    assert total[0] == "TOTAL"

    net_col = header.index("Neto")
    assert abs(float(total[net_col]) - sum(float(row[net_col]) for row in data)) < 0.01


def test_summary_csv_rejects_period_without_items(client, session):
    from sqlalchemy import text
    from app.models import PayrollItem

    pid = _seed(client, session, count=1)
    # API 本身不允许建空期间，这里模拟历史脏数据：建好后员工被删干净。
    # PG 会检查所有 payroll_item 子表的外键（明细/组件/预支核销/工资条/付款），
    # SQLite 默认没开 FK，过去这条用例只在 PG 上暴露。
    for table, item_col in (
        ("payroll_item_detail", "item_id"),
        ("payroll_item_component", "item_id"),
        ("payroll_advance_application", "payroll_item_id"),
        ("payroll_payslip_issue", "item_id"),
        ("payroll_payment", "item_id"),
    ):
        session.execute(
            text(f"DELETE FROM {table} WHERE {item_col} IN "
                 "(SELECT id FROM payroll_item WHERE period_id = :pid)"),
            {"pid": pid},
        )
    for item in session.exec(
        select(PayrollItem).where(PayrollItem.period_id == pid)
    ).all():
        session.delete(item)
    session.commit()
    empty = client.get(f"/api/payroll/periods/{pid}/summary-csv")
    assert empty.status_code == 400
