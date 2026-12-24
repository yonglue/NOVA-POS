"""工资条、工资周期 PDF 和工资条发放历史路由。"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import (
    PayrollItem,
    PayrollItemComponent,
    PayrollPayslipIssue,
    PayrollPeriod,
)
from app.services.config_service import read_system_settings
from app.services.doc_pdf import (
    build_payroll_pdf,
    build_payroll_slip_80mm_pdf,
    build_payroll_slip_pdf,
    ve_now,
)
from app.services.print_templates import template_layout


router = APIRouter(tags=["工资 Nómina"])
PAYSLIP_TEMPLATE_A4 = "A4_2UP_V2"
PAYSLIP_TEMPLATE_80MM = "80MM_V1"


@router.get("/api/payroll/periods/{period_id}/items/{item_id}/payslip")
def export_item_payslip(
    period_id: int,
    item_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    components = session.exec(
        select(PayrollItemComponent)
        .where(PayrollItemComponent.item_id == item_id)
        .order_by(PayrollItemComponent.id)
    ).all()
    pdf_path = os.path.join(UPLOAD_DIR, f"payslip_{period.id}_{item.id}.pdf")
    build_payroll_slip_pdf(
        pdf_path=pdf_path,
        period=period,
        item=item,
        components=components,
        settings=read_system_settings(session),
        operator_label=actor.username,
        layout=template_layout(session, "payroll_slip", "a4"),
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    code = item.employee_code or item.staff_username or item.id
    doc_no = f"REC-{period.id}-{item.id}"
    copy_no = len(
        session.exec(
            select(PayrollPayslipIssue).where(
                PayrollPayslipIssue.item_id == item.id,
                PayrollPayslipIssue.template_version == PAYSLIP_TEMPLATE_A4,
            )
        ).all()
    ) + 1
    digest = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()
    session.add(
        PayrollPayslipIssue(
            period_id=period.id,
            item_id=item.id,
            employee_id=item.employee_id,
            employee_code=str(code),
            doc_no=doc_no,
            copy_no=copy_no,
            issued_at=ve_now(),
            issued_by=actor.username,
            pdf_sha256=digest,
            template_version=PAYSLIP_TEMPLATE_A4,
        )
    )
    session.commit()
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"recibo_{code}_{period.period_start}.pdf",
        headers={
            "X-Payslip-Copy": str(copy_no),
            "X-Payslip-Doc-No": doc_no,
            "X-Payslip-SHA256": digest,
        },
    )


@router.get("/api/payroll/periods/{period_id}/items/{item_id}/payslip80")
def export_item_payslip_80mm(
    period_id: int,
    item_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    components = session.exec(
        select(PayrollItemComponent)
        .where(PayrollItemComponent.item_id == item_id)
        .order_by(PayrollItemComponent.id)
    ).all()
    pdf_path = os.path.join(UPLOAD_DIR, f"payslip80_{period.id}_{item.id}.pdf")
    build_payroll_slip_80mm_pdf(
        pdf_path=pdf_path,
        period=period,
        item=item,
        components=components,
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    code = item.employee_code or item.staff_username or item.id
    doc_no = f"REC-{period.id}-{item.id}"
    copy_no = len(
        session.exec(
            select(PayrollPayslipIssue).where(
                PayrollPayslipIssue.item_id == item.id,
                PayrollPayslipIssue.template_version == PAYSLIP_TEMPLATE_80MM,
            )
        ).all()
    ) + 1
    digest = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()
    session.add(
        PayrollPayslipIssue(
            period_id=period.id,
            item_id=item.id,
            employee_id=item.employee_id,
            employee_code=str(code),
            doc_no=doc_no,
            copy_no=copy_no,
            issued_at=ve_now(),
            issued_by=actor.username,
            pdf_sha256=digest,
            template_version=PAYSLIP_TEMPLATE_80MM,
        )
    )
    session.commit()
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"recibo80_{code}_{period.period_start}.pdf",
        headers={
            "X-Payslip-Copy": str(copy_no),
            "X-Payslip-Doc-No": doc_no,
            "X-Payslip-SHA256": digest,
            "X-Payslip-Template": PAYSLIP_TEMPLATE_80MM,
        },
    )


@router.get("/api/payroll/periods/{period_id}/items/{item_id}/payslip/issues")
def list_payslip_issues(
    period_id: int,
    item_id: int,
    template: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    stmt = select(PayrollPayslipIssue).where(PayrollPayslipIssue.item_id == item_id)
    if template:
        stmt = stmt.where(PayrollPayslipIssue.template_version == template)
    issues = session.exec(
        stmt.order_by(PayrollPayslipIssue.copy_no.desc())
    ).all()
    return [
        {
            "id": row.id,
            "doc_no": row.doc_no,
            "copy_no": row.copy_no,
            "issued_at": row.issued_at,
            "issued_by": row.issued_by,
            "pdf_sha256": row.pdf_sha256,
            "template_version": row.template_version,
        }
        for row in issues
    ]


@router.get("/api/payroll/periods/{period_id}/pdf")
def export_period_pdf(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    items = session.exec(
        select(PayrollItem)
        .where(PayrollItem.period_id == period_id)
        .order_by(PayrollItem.staff_username)
    ).all()
    pdf_path = os.path.join(UPLOAD_DIR, f"payroll_{period.id}.pdf")
    build_payroll_pdf(
        pdf_path=pdf_path,
        period=period,
        items=items,
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"nomina_{period.period_start}_{period.period_end}.pdf",
    )
