"""Nómina VE 生产前试跑：只在隔离 PostgreSQL 库跑，不碰开发/生产数据。

用法：
    TK_DATABASE_URL=postgresql+psycopg://.../tos_payroll_dryrun_xxx \
    .venv/bin/python scripts/payroll_dry_run.py

前置：目标库已执行 `alembic upgrade head`，库名必须含 `dryrun`。
产物：/tmp/payroll_dry_run_<日期>/ 下的工资条、银行 TXT 和对账数据；
      报告写到 docs/payroll_dry_run.md。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

import fitz
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import models as _models  # noqa: F401
from app.config import DATABASE_URL
from app.deps import Actor, get_current_actor
from app.database import get_session
from app.main import app
from app.models import (
    Employee,
    PayrollBankExport,
    PayrollPayment,
    PayrollPayslipIssue,
    PayrollPeriod,
    PayrollProfile,
)
from app.services.config_service import read_system_settings
from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

ARTIFACT_DIR = Path("/tmp") / f"payroll_dry_run_{date.today().isoformat()}"
REPORT_PATH = ROOT / "docs" / "payroll_dry_run.md"
JSON_PATH = ROOT / "docs" / "payroll_dry_run.json"
PERIOD_START = "2026-11-01"
PERIOD_END = "2026-11-21"
BCV_RATE = 100.0


def _fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def _money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check(rows: list[dict], name: str, ok: bool, detail: str) -> None:
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Nómina VE 生产前试跑")
    parser.add_argument("--reset", action="store_true", help="清空 dryrun 库后重跑")
    args = parser.parse_args()
    parsed = urlparse(DATABASE_URL)
    db_name = (parsed.path or "").lstrip("/")
    if "dryrun" not in db_name:
        _fail(f"拒绝在非隔离库运行：{db_name}（库名必须含 dryrun）")
    if parsed.scheme.startswith("sqlite"):
        _fail("本脚本要求 PostgreSQL；SQLite 请走 pytest，避免误判生产行为")

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

    def _session_override():
        with Session(engine) as session:
            yield session

    def _actor_override():
        return Actor(username="dryrun_bot", role="super_admin", permissions=["*"])

    app.dependency_overrides[get_session] = _session_override
    app.dependency_overrides[get_current_actor] = _actor_override
    client = TestClient(app)
    checks: list[dict] = []

    with Session(engine) as probe:
        probe.exec(select(PayrollPeriod)).all()  # 探针，确认库可读
        has_employees = bool(probe.exec(select(Employee)).all())
    if has_employees:
        if not args.reset:
            _fail("目标 dryrun 库已有员工，拒绝复用；加 --reset 或新建一个空库再跑")
        names = ", ".join(f'"{table.name}"' for table in SQLModel.metadata.sorted_tables)
        with engine.begin() as conn:
            conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))

    with Session(engine) as session:
        seed_reference_parameters(session, activate=True)
        seed_demo_employees(session, count=5)
        employees = session.exec(select(Employee).order_by(Employee.employee_code)).all()
        for employee in employees:
            employee.id_number = employee.id_number or f"V-{employee.id:08d}"
            profile = session.exec(
                select(PayrollProfile).where(PayrollProfile.employee_id == employee.id)
            ).one()
            profile.bank_name = "Banco de Venezuela"
            profile.bank_account = f"0102{employee.id:016d}"
            profile.account_holder = employee.full_name
            profile.payment_method = "TRANSFER"
            session.add(employee)
            session.add(profile)
        session.commit()
        employee_ids = [employee.id for employee in employees]

    res = client.post(
        "/api/payroll/periods",
        json={
            "period_start": PERIOD_START,
            "period_end": PERIOD_END,
            "employee_ids": employee_ids,
            "bcv_rate": BCV_RATE,
        },
    )
    if res.status_code != 200:
        _fail(f"建期失败 {res.status_code}: {res.text}")
    period = res.json()
    pid = period["id"]
    period = client.get(f"/api/payroll/periods/{pid}").json()
    _check(checks, "建期", len(period["items"]) == 5, f"{len(period['items'])} 名员工，期间 #{pid}")

    res = client.put(f"/api/payroll/periods/{pid}", json={"status": "APPROVED"})
    if res.status_code != 200:
        _fail(f"审批失败 {res.status_code}: {res.text}")
    period = client.get(f"/api/payroll/periods/{pid}").json()
    _check(
        checks,
        "审批与成本过账",
        period["status"] == "APPROVED" and (period.get("cost_status") in {"POSTED", "NONE"}),
        f"status={period['status']}, cost_status={period.get('cost_status')}, cost_total_usd={period.get('cost_total_usd')}",
    )

    items = period["items"]
    total_net_ves = sum((_money(row.get("net_ves")) for row in items), Decimal("0.00"))
    total_net_usd = sum((_money(row.get("net_usd")) for row in items), Decimal("0.00"))
    _check(
        checks,
        "期间净额",
        total_net_ves > 0,
        f"VES {total_net_ves:.2f} · USD {total_net_usd:.2f}",
    )

    payslip_rows = []
    for row in items:
        item_id = row["id"]
        code = row["employee_code"]
        a4 = client.get(f"/api/payroll/periods/{pid}/items/{item_id}/payslip")
        small = client.get(f"/api/payroll/periods/{pid}/items/{item_id}/payslip80")
        if a4.status_code != 200 or small.status_code != 200:
            _fail(f"工资条下载失败 {code}: A4={a4.status_code}, 80mm={small.status_code}")
        a4_path = ARTIFACT_DIR / f"a4_{code}.pdf"
        small_path = ARTIFACT_DIR / f"80mm_{code}.pdf"
        a4_path.write_bytes(a4.content)
        small_path.write_bytes(small.content)
        a4_doc = fitz.open(a4_path)
        small_doc = fitz.open(small_path)
        width_80 = small_doc[0].rect.width
        expected_80 = 80 * 72 / 25.4
        payslip_rows.append(
            {
                "code": code,
                "a4_pages": a4_doc.page_count,
                "a4_path": str(a4_path),
                "80mm_pages": small_doc.page_count,
                "80mm_width_mm": round(width_80 / 72 * 25.4, 2),
                "80mm_path": str(small_path),
                "a4_copy": a4.headers.get("x-payslip-copy"),
                "80mm_copy": small.headers.get("x-payslip-copy"),
            }
        )
        _check(
            checks,
            f"工资条 {code}",
            a4_doc.page_count >= 1 and small_doc.page_count == 1 and abs(width_80 - expected_80) < 2,
            f"A4 {a4_doc.page_count} 页，80mm {width_80 / 72 * 25.4:.2f}mm，A4副本 {a4.headers.get('x-payslip-copy')}，80mm副本 {small.headers.get('x-payslip-copy')}",
        )
        a4_doc.close()
        small_doc.close()

    a4_issues = sum(
        len(client.get(f"/api/payroll/periods/{pid}/items/{row['id']}/payslip/issues?template=A4_2UP_V2").json())
        for row in items
    )
    small_issues = sum(
        len(client.get(f"/api/payroll/periods/{pid}/items/{row['id']}/payslip/issues?template=80MM_V1").json())
        for row in items
    )
    _check(checks, "发放审计", a4_issues == 5 and small_issues == 5, f"A4 {a4_issues} 条，80mm {small_issues} 条")

    ves_txt = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    if ves_txt.status_code != 200:
        _fail(f"银行 TXT VES 失败 {ves_txt.status_code}: {ves_txt.text}")
    ves_path = ARTIFACT_DIR / f"nomina_{PERIOD_START}_{PERIOD_END}_ves.txt"
    ves_path.write_bytes(ves_txt.content)
    ves_details = [line for line in ves_txt.text.splitlines() if line.startswith("DETALLE;")]
    ves_total = sum((Decimal(line.split(";")[7]) for line in ves_details), Decimal("0.00"))
    _check(
        checks,
        "银行 TXT VES",
        len(ves_details) == 5 and ves_total == total_net_ves == Decimal(ves_txt.headers["x-bank-txt-total"]),
        f"{len(ves_details)} 笔，合计 {ves_total:.2f}，SHA {ves_txt.headers['x-bank-txt-sha256'][:12]}",
    )

    usd_txt = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=USD")
    usd_path = ARTIFACT_DIR / f"nomina_{PERIOD_START}_{PERIOD_END}_usd.txt"
    if usd_txt.status_code == 200:
        usd_path.write_bytes(usd_txt.content)
        usd_details = [line for line in usd_txt.text.splitlines() if line.startswith("DETALLE;")]
        usd_total = sum((Decimal(line.split(";")[7]) for line in usd_details), Decimal("0.00"))
        _check(
            checks,
            "银行 TXT USD",
            len(usd_details) >= 1 and usd_total == total_net_usd,
            f"{len(usd_details)} 笔，合计 {usd_total:.2f}，SHA {usd_txt.headers['x-bank-txt-sha256'][:12]}",
        )
    else:
        _check(checks, "银行 TXT USD", total_net_usd <= 0, f"无 USD 需导出，API={usd_txt.status_code}")

    first = items[0]
    first_id = first["id"]
    first_net_ves = _money(first.get("net_ves"))
    partial_amount = _money(min(Decimal("25.00"), max(Decimal("1.00"), first_net_ves / 2)))
    res = client.post(
        f"/api/payroll/periods/{pid}/items/{first_id}/payment",
        json={
            "amount": float(partial_amount),
            "currency": "VES",
            "payment_method": "TRANSFER",
            "reference": "DRYRUN-PARTIAL",
        },
    )
    if res.status_code != 200:
        _fail(f"部分付款失败 {res.status_code}: {res.text}")
    partial = res.json()
    payment_id = partial["payment"]["id"]
    period_after_partial = client.get(f"/api/payroll/periods/{pid}").json()
    partial_item = next(row for row in period_after_partial["items"] if row["id"] == first_id)
    _check(
        checks,
        "部分付款",
        _money(partial_item["paid_ves"]) == partial_amount and partial_item["payment_status"] == "PARTIAL",
        f"{first['employee_code']} 已付 Bs {partial_amount:.2f}，状态 {partial_item['payment_status']}",
    )

    res = client.post(
        f"/api/payroll/periods/{pid}/items/{first_id}/payments/{payment_id}/reverse",
        json={"reason": "DRYRUN 部分付款冲回"},
    )
    if res.status_code != 200:
        _fail(f"部分付款反转失败 {res.status_code}: {res.text}")
    after_reverse = res.json()
    _check(
        checks,
        "部分付款反转",
        after_reverse["payment"]["status"] == "REVERSED" and _money(after_reverse["item"]["paid_ves"]) == 0,
        f"流水 #{payment_id} REVERSED，余额回到 Bs 0.00",
    )

    full_payment_ids: dict[int, list[int]] = {}
    for row in items:
        item_id = row["id"]
        full_payment_ids[item_id] = []
        for currency, net_field in (("VES", "net_ves"), ("USD", "net_usd")):
            net = _money(row.get(net_field))
            if net <= 0:
                continue
            res = client.post(
                f"/api/payroll/periods/{pid}/items/{item_id}/payment",
                json={
                    "amount": float(net),
                    "currency": currency,
                    "payment_method": "TRANSFER",
                    "reference": f"DRYRUN-FULL-{row['employee_code']}-{currency}",
                },
            )
            if res.status_code != 200:
                _fail(f"全额付款失败 {row['employee_code']} {currency}: {res.status_code} {res.text}")
            full_payment_ids[item_id].append(res.json()["payment"]["id"])

    period_paid = client.get(f"/api/payroll/periods/{pid}").json()
    _check(
        checks,
        "全员付清",
        period_paid["status"] == "PAID"
        and all(row["payment_status"] == "PAID" for row in period_paid["items"])
        and _money(period_paid["total_paid_ves"]) == total_net_ves,
        f"status={period_paid['status']}，已付 VES {period_paid['total_paid_ves']}，净额 VES {total_net_ves:.2f}",
    )

    first_payment_id = full_payment_ids[first_id][0]
    res = client.post(
        f"/api/payroll/periods/{pid}/items/{first_id}/payments/{first_payment_id}/reverse",
        json={"reason": "DRYRUN 全额付款冲回"},
    )
    if res.status_code != 200:
        _fail(f"全额付款反转失败 {res.status_code}: {res.text}")
    reopened = res.json()
    _check(
        checks,
        "付清后反转退回 APPROVED",
        reopened["period"]["status"] == "APPROVED" and reopened["item"]["payment_status"] == "UNPAID",
        f"期间 {reopened['period']['status']}，{first['employee_code']} {reopened['item']['payment_status']}",
    )

    res = client.post(
        f"/api/payroll/periods/{pid}/items/{first_id}/payment",
        json={
            "amount": float(first_net_ves),
            "currency": "VES",
            "payment_method": "TRANSFER",
            "reference": "DRYRUN-REPAY",
        },
    )
    if res.status_code != 200:
        _fail(f"补付失败 {res.status_code}: {res.text}")
    final_period = client.get(f"/api/payroll/periods/{pid}").json()
    _check(
        checks,
        "补付后重新 PAID",
        final_period["status"] == "PAID" and _money(final_period["total_paid_ves"]) == total_net_ves,
        f"status={final_period['status']}，已付 VES {final_period['total_paid_ves']}",
    )

    with Session(engine) as session:
        bank_audits = session.exec(
            select(PayrollBankExport).where(PayrollBankExport.period_id == pid)
        ).all()
        payslip_audits = session.exec(
            select(PayrollPayslipIssue).where(PayrollPayslipIssue.period_id == pid)
        ).all()
        payments = session.exec(
            select(PayrollPayment).where(PayrollPayment.period_id == pid)
        ).all()
        _check(
            checks,
            "审计落库",
            len(bank_audits) == 2 and len(payslip_audits) == 10 and len(payments) >= 7,
            f"bank_export {len(bank_audits)}，payslip_issue {len(payslip_audits)}，payment 流水 {len(payments)}",
        )
        _check(
            checks,
            "流水状态",
            all(row.status in {"ACTIVE", "REVERSED"} for row in payments)
            and sum(1 for row in payments if row.status == "REVERSED") == 2,
            "2 条 DRYRUN 反转流水，其余 ACTIVE",
        )

    all_ok = all(row["ok"] for row in checks)
    summary = {
        "database": db_name,
        "period_id": pid,
        "period": f"{PERIOD_START} → {PERIOD_END}",
        "employees": 5,
        "total_net_ves": float(total_net_ves),
        "total_net_usd": float(total_net_usd),
        "status": "PASS" if all_ok else "FAIL",
        "checks": checks,
        "payslips": payslip_rows,
        "artifacts": {
            "ves_txt": str(ves_path),
            "usd_txt": str(usd_path) if usd_path.exists() else None,
        },
    }
    JSON_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(summary, checks, payslip_rows, ves_path, usd_path)
    print(f"\n{'PASS' if all_ok else 'FAIL'}  {len([r for r in checks if r['ok']])}/{len(checks)} checks")
    print(f"report: {REPORT_PATH}")
    print(f"artifacts: {ARTIFACT_DIR}")
    if not all_ok:
        raise SystemExit(1)


def write_report(summary, checks, payslip_rows, ves_path, usd_path) -> None:
    lines = [
        "# Nómina VE 生产前试跑报告",
        "",
        f"- 日期：{date.today().isoformat()}",
        f"- 隔离库：`{summary['database']}`",
        f"- 期间：`{summary['period']}` · 期间 #{summary['period_id']}",
        f"- 数据：5 名 DEMO 合成员工（不是真实员工，不用于申报）",
        f"- 结论：**{summary['status']}** · {len([r for r in checks if r['ok']])}/{len(checks)} 项通过",
        "",
        "## 对账摘要",
        "",
        "| 项目 | 金额/结果 |",
        "|---|---:|",
        f"| 净额 VES | {summary['total_net_ves']:,.2f} |",
        f"| 净额 USD | {summary['total_net_usd']:,.2f} |",
        f"| 银行 TXT VES | {ves_path.name} |",
        f"| 银行 TXT USD | {usd_path.name if usd_path.exists() else '—'} |",
        "",
        "## 检查项",
        "",
        "| 结果 | 检查 | 证据 |",
        "|---|---|---|",
    ]
    for row in checks:
        lines.append(f"| {'PASS' if row['ok'] else 'FAIL'} | {row['name']} | {row['detail']} |")
    lines += [
        "",
        "## 工资条",
        "",
        "| 工号 | A4 页数 | 80mm 页数 | 80mm 宽度 | A4 副本 | 80mm 副本 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in payslip_rows:
        lines.append(
            f"| {row['code']} | {row['a4_pages']} | {row['80mm_pages']} | {row['80mm_width_mm']} mm | {row['a4_copy']} | {row['80mm_copy']} |"
        )
    lines += [
        "",
        "## 产物",
        "",
        f"- 报告 JSON：`{JSON_PATH}`",
        f"- 目录：`{ARTIFACT_DIR}`",
        f"- VES TXT：`{ves_path}`",
        f"- USD TXT：`{usd_path}`" if usd_path.exists() else "- USD TXT：无 USD 净额",
        "",
        "## 本次未覆盖",
        "",
        "- 真实银行模板的固定宽度、账号校验位、批次头尾和上传回执。",
        "- 公司 IVSS 风险等级、LOPCYMAT 费率、ISLR 代扣/AR-I 等公司事实。",
        "- 真实员工、历史工资 cutover、期初福利/预支余额。",
        "- 物理 A4/80mm 打印机、边距、裁切线与扫描回读。",
        "",
        "> 本报告只证明隔离 PostgreSQL 上的业务链路和金额对账；不是税务/法律意见，也不能替代公司登记资料。",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
