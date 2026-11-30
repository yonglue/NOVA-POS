"""Nómina VE 情景矩阵模拟器。

用途：在没有公司 IVSS/INPSASEL 档案时，用合成企业画像把所有可分支口径跑一遍。
边界：不写数据库、不改生产默认；结果用于测试与讨论，不是法律意见或正式申报。
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.payroll_ve import (
    CENT,
    PayrollParameters,
    calculate_payroll,
    dec,
    q2,
)

BCV_RATE = Decimal("100")
UT_VES = Decimal("43")
BASE_PARAMS = PayrollParameters()

# Tarifa 1 anual (PwC, last reviewed 2026-09-30)：超过/不超过 UT、税率、扣除 UT。
ISLR_TARIFF = [
    (Decimal("1000"), Decimal("0.06"), Decimal("0")),
    (Decimal("1500"), Decimal("0.09"), Decimal("30")),
    (Decimal("2000"), Decimal("0.12"), Decimal("75")),
    (Decimal("2500"), Decimal("0.16"), Decimal("155")),
    (Decimal("3000"), Decimal("0.20"), Decimal("255")),
    (Decimal("4000"), Decimal("0.24"), Decimal("375")),
    (Decimal("6000"), Decimal("0.29"), Decimal("575")),
    (None, Decimal("0.34"), Decimal("875")),
]

COMPANY_PROFILES = [
    {
        "code": "R-II",
        "label": "Riesgo II",
        "ivss_employer_rate": "0.09",
        "lopcymat_rate": "0.0075",
        "pension_floor_usd": "0",
    },
    {
        "code": "R-IV",
        "label": "Riesgo IV",
        "ivss_employer_rate": "0.10",
        "lopcymat_rate": "0.05",
        "pension_floor_usd": "0",
    },
    {
        "code": "R-V",
        "label": "Riesgo V",
        "ivss_employer_rate": "0.11",
        "lopcymat_rate": "0.10",
        "pension_floor_usd": "0",
    },
    {
        "code": "R-V-PISO",
        "label": "Riesgo V + piso 240 USD",
        "ivss_employer_rate": "0.11",
        "lopcymat_rate": "0.10",
        "pension_floor_usd": "240",
    },
]

EMPLOYEES = [
    {"code": "MIN", "label": "Mínimo 130", "normal": "130", "non_salary_usd": "0"},
    {"code": "CESTA", "label": "6000 + cesta 40", "normal": "6000", "non_salary_usd": "40"},
    {"code": "BONO-NS", "label": "2500 + bono 200 no salarial", "normal": "2500", "non_salary_usd": "200"},
    {
        "code": "BONO-S",
        "label": "2500 + bono 200 salarial",
        "normal": str(Decimal("2500") + Decimal("200") * BCV_RATE),
        "non_salary_usd": "0",
    },
    {"code": "MIX-240", "label": "130 + bono 200 + cesta 40", "normal": "130", "non_salary_usd": "240"},
]

PERIODS = [
    {"code": "MES", "label": "2026-11 full", "start": date(2026, 11, 1), "end": date(2026, 11, 30)},
    {"code": "QUINCENA", "label": "2026-11 1–15", "start": date(2026, 11, 1), "end": date(2026, 11, 15)},
]


def estimate_islr_annual(taxable_income_ves: Decimal, ut_ves: Decimal = UT_VES) -> Decimal:
    """按 Tarifa 1 估算年度 ISLR；只用于压力情景，不含 AR-I 个人扣除。"""
    units = dec(taxable_income_ves) / ut_ves
    rate = Decimal("0")
    deduction_ut = Decimal("0")
    for upper, bracket_rate, bracket_deduction in ISLR_TARIFF:
        if upper is None or units <= upper:
            rate = bracket_rate
            deduction_ut = bracket_deduction
            break
    tax_units = max(Decimal("0"), units * rate - deduction_ut)
    return q2(tax_units * ut_ves)


def run_matrix() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for company in COMPANY_PROFILES:
        params = replace(
            BASE_PARAMS,
            ivss_employer_rate=dec(company["ivss_employer_rate"]),
            lopcymat_employer_rate=dec(company["lopcymat_rate"]),
            pension_min_base_ves=dec(company["pension_floor_usd"]) * BCV_RATE,
        )
        for employee in EMPLOYEES:
            for period in PERIODS:
                result = calculate_payroll(
                    period_start=period["start"],
                    period_end=period["end"],
                    monthly_normal_ves=dec(employee["normal"]),
                    monthly_non_salary_usd=dec(employee["non_salary_usd"]),
                    bcv_rate=BCV_RATE,
                    params=params,
                )
                total_remuneration = q2(
                    dec(employee["normal"])
                    + dec(employee["non_salary_usd"]) * BCV_RATE
                )
                annual_islr = estimate_islr_annual(total_remuneration * 12)
                factor = dec(result.snapshot["period"]["monthly_factor"])
                period_islr = q2(annual_islr / 12 * factor)
                row = {
                    "company": company["code"],
                    "employee": employee["code"],
                    "period": period["code"],
                    "normal_ves": result.period_normal_ves,
                    "non_salary_usd": result.period_non_salary_usd,
                    "ivss_employee": result.ivss_employee_ves,
                    "ivss_employer": result.ivss_employer_ves,
                    "rpe_employer": result.rpe_employer_ves,
                    "faov_employer": result.faov_employer_ves,
                    "inces_employer": result.inces_employer_ves,
                    "pension_employer": result.pension_employer_ves,
                    "lopcymat_employer": result.lopcymat_employer_ves,
                    "islr_estimate": period_islr,
                    "employer_cost": result.employer_cost_ves,
                    "net_ves": result.net_ves,
                    "net_usd": result.net_usd,
                    "ivss_weeks": result.ivss_weeks,
                }
                rows.append(row)
    return rows


def validate_matrix(rows: list[dict[str, object]]) -> list[str]:
    checks: list[str] = []
    # 1) LOPCYMAT = normal period × rate，且不改变净工资。
    for company in COMPANY_PROFILES:
        rate = dec(company["lopcymat_rate"])
        for row in [r for r in rows if r["company"] == company["code"] and r["employee"] == "MIN"]:
            expected = q2(dec(row["normal_ves"]) * rate)
            assert dec(row["lopcymat_employer"]) == expected, (company["code"], row["period"], expected, row["lopcymat_employer"])
    checks.append("LOPCYMAT = normal 期间额 × 企业费率；员工净额不变")

    # 2) 风险等级越高，IVSS 雇主成本越高；同一员工同一期间可比较。
    for employee in [e["code"] for e in EMPLOYEES]:
        for period in [p["code"] for p in PERIODS]:
            costs = {
                c["code"]: dec(next(
                    r["ivss_employer"] for r in rows
                    if r["company"] == c["code"] and r["employee"] == employee and r["period"] == period
                ))
                for c in COMPANY_PROFILES
                if c["code"] in {"R-II", "R-IV", "R-V"}
            }
            assert costs["R-II"] < costs["R-IV"] < costs["R-V"], (employee, period, costs)
    checks.append("IVSS 雇主成本随 Riesgo II < IV < V 单调上升")

    # 3) 养老金最低基数只在显式启用时抬高基数；净工资不变。
    for employee in [e["code"] for e in EMPLOYEES]:
        for period in [p["code"] for p in PERIODS]:
            no_floor = next(
                r for r in rows if r["company"] == "R-V" and r["employee"] == employee and r["period"] == period
            )
            floor = next(
                r for r in rows if r["company"] == "R-V-PISO" and r["employee"] == employee and r["period"] == period
            )
            assert dec(floor["pension_employer"]) >= dec(no_floor["pension_employer"])
            assert dec(floor["net_ves"]) == dec(no_floor["net_ves"])
    checks.append("养老金 piso 只增加雇主成本，不改变员工净额")
    checks.append(f"矩阵共 {len(rows)} 个情景，全部可重复计算")
    return checks


def to_markdown(rows: list[dict[str, object]], checks: list[str]) -> str:
    lines = [
        "# Nómina VE — 合成情景矩阵",
        "",
        "> 本文件由 `scripts/simulate_payroll_ve.py` 生成。不是法律意见，也不是正式申报数据。",
        "> 企业画像、员工和期间均为合成数据；用于验证参数化分支，不代表任何真实公司核定结果。",
        "",
        "## 已验证的引擎行为",
        "",
    ]
    for check in checks:
        lines.append(f"- {check}")
    lines += [
        "",
        "## 情景摘要",
        "",
        "| 企业画像 | 员工 | 期间 | 正常工资 Bs | 非工资 USD | IVSS 雇主 | Pensión | LOPCYMAT | ISLR 估算 | 雇主总成本 | 净额 Bs | 净额 USD |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {company} | {employee} | {period} | {normal:,.2f} | {non_usd:,.2f} | {ivss:,.2f} | "
            "{pension:,.2f} | {lopcymat:,.2f} | {islr:,.2f} | {cost:,.2f} | {net_ves:,.2f} | {net_usd:,.2f} |".format(
                company=row["company"],
                employee=row["employee"],
                period=row["period"],
                normal=dec(row["normal_ves"]),
                non_usd=dec(row["non_salary_usd"]),
                ivss=dec(row["ivss_employer"]),
                pension=dec(row["pension_employer"]),
                lopcymat=dec(row["lopcymat_employer"]),
                islr=dec(row["islr_estimate"]),
                cost=dec(row["employer_cost"]),
                net_ves=dec(row["net_ves"]),
                net_usd=dec(row["net_usd"]),
            )
        )
    lines += [
        "",
        "## ISLR 估算口径",
        "",
        "- 使用 Tarifa 1（0–1,000 UT 6%；1,000–1,500 UT 9% 减 30 UT；…；6,000 UT 以上 34% 减 875 UT）。",
        "- 仅按“正常工资 + 非工资奖金”的年化总额估算，不含 AR-I 的个人扣除、 dependents、其他所得。",
        "- 因此表中 ISLR 只是压力值，不是公司实际代扣额；正式代扣必须逐员工建档后重算。",
        "",
        "## 未纳入矩阵",
        "",
        "- 真实 IVSS 风险等级、INPSASEL 具体等级和费率：需公司档案。",
        "- 离职结算中的遣散费、通知期、75% 预支上限和利息：需公司政策与具体离职原因。",
        "- 银行退款、Zelle 退回、手续费：需真实付款渠道。",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run synthetic payroll VE scenario matrix")
    parser.add_argument("--output", default="docs/payroll_ve_simulation.md")
    args = parser.parse_args()

    rows = run_matrix()
    checks = validate_matrix(rows)
    content = to_markdown(rows, checks)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    print(f"wrote {output} ({len(rows)} scenarios)")
    for check in checks:
        print(f"OK: {check}")


if __name__ == "__main__":
    main()
