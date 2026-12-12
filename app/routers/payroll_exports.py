"""工资导出路由：期间汇总 CSV 与银行导出留痕列表。

只放读接口。会写 PayrollBankExport 的 bank-txt 仍留在主路由，
下一步单独迁移并补副作用回归。
"""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PayrollBankExport, PayrollItem, PayrollPeriod
from app.services.doc_pdf import ve_now
from app.services.payroll_bank import build_payroll_bank_txt


router = APIRouter(tags=["工资 Nómina"])


@router.get("/api/payroll/periods/{period_id}/summary-csv")
def export_period_summary_csv(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    """期间汇总：每人一行 + 合计行。

    现有的三种导出都是"发钱"用的（TXT bancario 给银行、PDF 给批次打印、
    逐人 recibo 给员工），没有一张能给会计看"这期一共多少、谁还没付"。
    """
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    items = list(
        session.exec(
            select(PayrollItem)
            .where(PayrollItem.period_id == period_id)
            .order_by(PayrollItem.employee_code)
        ).all()
    )
    if not items:
        raise HTTPException(status_code=400, detail="El período no tiene empleados calculados")

    def cell(value) -> str:
        text = str(value if value is not None else "")
        # 姓名/备注以 = + - @ 开头时 Excel 会当公式执行
        return "'" + text if text.startswith(("=", "+", "-", "@")) else text

    def money(value) -> str:
        return f"{float(value or 0):.2f}"

    legal = period.calculation_mode == "VE_LEGAL"
    output = io.StringIO()
    output.write("\ufeff")  # BOM：Windows 版 Excel 打开才不乱码
    writer = csv.writer(output)

    if legal:
        header = [
            "Código", "Empleado", "Tipo", "Base normal Bs", "Base integral Bs",
            "Neto Bs", "Neto USD", "Costo patronal Bs",
            "Pagado Bs", "Pagado USD", "Pendiente Bs", "Pendiente USD", "Estado",
        ]
        writer.writerow(header)
        totals = [0.0] * 9
        for item in items:
            net_ves = float(item.net_ves or 0)
            net_usd = float(item.net_usd or 0)
            paid_ves = float(item.paid_ves or 0)
            paid_usd = float(item.paid_usd or 0)
            values = [
                float(item.normal_base_ves or 0),
                float(item.integral_base_ves or 0),
                net_ves,
                net_usd,
                float(item.employer_cost_ves or 0),
                paid_ves,
                paid_usd,
                net_ves - paid_ves,
                net_usd - paid_usd,
            ]
            for index, value in enumerate(values):
                totals[index] += value
            writer.writerow(
                [
                    cell(item.employee_code or ""),
                    cell(item.employee_name or item.staff_full_name or ""),
                    cell(item.salary_type or ""),
                    *[money(value) for value in values],
                    cell(item.payment_status or ""),
                ]
            )
        writer.writerow(
            ["TOTAL", cell(f"{len(items)} empleados"), "", *[money(v) for v in totals], ""]
        )
    else:
        header = [
            "Código", "Empleado", "Tipo", "Moneda",
            "Salario base", "Bonos", "Bruto", "Deducciones", "Neto",
            "Pagado", "Pendiente", "Estado",
        ]
        writer.writerow(header)
        totals = [0.0] * 7
        for item in items:
            net = float(item.net_salary or 0)
            paid = float(item.paid_amount or 0)
            values = [
                float(item.base_salary or 0),
                float(item.bonus or 0),
                float(item.gross_salary or 0),
                float(item.deductions or 0),
                net,
                paid,
                net - paid,
            ]
            for index, value in enumerate(values):
                totals[index] += value
            writer.writerow(
                [
                    cell(item.employee_code or ""),
                    cell(item.employee_name or item.staff_full_name or ""),
                    cell(item.salary_type or ""),
                    cell((item.currency or "USD").upper()),
                    *[money(value) for value in values],
                    cell(item.payment_status or ""),
                ]
            )
        writer.writerow(
            ["TOTAL", cell(f"{len(items)} empleados"), "", "", *[money(v) for v in totals], ""]
        )

    output.seek(0)
    filename = f"nomina_{period.period_start}_{period.period_end}_resumen.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )



@router.get("/api/payroll/periods/{period_id}/bank-exports")
def list_period_bank_exports(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    rows = session.exec(
        select(PayrollBankExport)
        .where(PayrollBankExport.period_id == period_id)
        .order_by(PayrollBankExport.id.desc())
    ).all()
    return [
        {
            "id": row.id,
            "currency": row.currency,
            "filename": row.filename,
            "sha256": row.sha256,
            "row_count": row.row_count,
            "total_amount": float(row.total_amount or 0),
            "exported_at": row.exported_at,
            "exported_by": row.exported_by,
        }
        for row in rows
    ]



@router.get("/api/payroll/periods/{period_id}/bank-txt")
def export_period_bank_txt(
    period_id: int,
    currency: str = Query("VES"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    if period.status not in {"APPROVED", "PAID"}:
        raise HTTPException(
            status_code=400,
            detail="Aprueba el período antes de exportar el archivo bancario",
        )
    try:
        data = build_payroll_bank_txt(session, period, currency=currency)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if data["row_count"] == 0:
        raise HTTPException(
            status_code=400,
            detail=f"No hay pagos transferibles en {data['currency']} para exportar; revise banco/cuenta y forma de pago",
        )

    session.add(
        PayrollBankExport(
            period_id=period.id,
            currency=data["currency"],
            filename=data["filename"],
            sha256=data["sha256"],
            row_count=data["row_count"],
            total_amount=float(data["total"]),
            exported_at=ve_now(),
            exported_by=actor.username,
        )
    )
    session.commit()
    return Response(
        content=data["content"],
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{data["filename"]}"',
            "X-Bank-Txt-SHA256": data["sha256"],
            "X-Bank-Txt-Count": str(data["row_count"]),
            "X-Bank-Txt-Skipped": str(data["skipped"]),
            "X-Bank-Txt-Total": f"{data['total']:.2f}",
            "X-Bank-Txt-Version": data["version"],
        },
    )
