# Nómina VE 生产前试跑报告

- 日期：2026-11-29
- 隔离库：`tos_payroll_dryrun_20261129`
- 期间：`2026-11-01 → 2026-11-21` · 期间 #1
- 数据：5 名 DEMO 合成员工（不是真实员工，不用于申报）
- 结论：**PASS** · 18/18 项通过

## 对账摘要

| 项目 | 金额/结果 |
|---|---:|
| 净额 VES | 9,545.71 |
| 净额 USD | 56.00 |
| 银行 TXT VES | nomina_2026-11-01_2026-11-21_ves.txt |
| 银行 TXT USD | nomina_2026-11-01_2026-11-21_usd.txt |

## 检查项

| 结果 | 检查 | 证据 |
|---|---|---|
| PASS | 建期 | 5 名员工，期间 #1 |
| PASS | 审批与成本过账 | status=APPROVED, cost_status=POSTED, cost_total_usd=172.97 |
| PASS | 期间净额 | VES 9545.71 · USD 56.00 |
| PASS | 工资条 DEMO-001 | A4 1 页，80mm 80.00mm，A4副本 1，80mm副本 1 |
| PASS | 工资条 DEMO-002 | A4 1 页，80mm 80.00mm，A4副本 1，80mm副本 1 |
| PASS | 工资条 DEMO-003 | A4 1 页，80mm 80.00mm，A4副本 1，80mm副本 1 |
| PASS | 工资条 DEMO-004 | A4 1 页，80mm 80.00mm，A4副本 1，80mm副本 1 |
| PASS | 工资条 DEMO-005 | A4 1 页，80mm 80.00mm，A4副本 1，80mm副本 1 |
| PASS | 发放审计 | A4 5 条，80mm 5 条 |
| PASS | 银行 TXT VES | 5 笔，合计 9545.71，SHA 2ad7796a9bb3 |
| PASS | 银行 TXT USD | 2 笔，合计 56.00，SHA f7fbde9b0a7f |
| PASS | 部分付款 | DEMO-001 已付 Bs 25.00，状态 PARTIAL |
| PASS | 部分付款反转 | 流水 #1 REVERSED，余额回到 Bs 0.00 |
| PASS | 全员付清 | status=PAID，已付 VES 9545.71，净额 VES 9545.71 |
| PASS | 付清后反转退回 APPROVED | 期间 APPROVED，DEMO-001 UNPAID |
| PASS | 补付后重新 PAID | status=PAID，已付 VES 9545.71 |
| PASS | 审计落库 | bank_export 2，payslip_issue 10，payment 流水 9 |
| PASS | 流水状态 | 2 条 DRYRUN 反转流水，其余 ACTIVE |

## 工资条

| 工号 | A4 页数 | 80mm 页数 | 80mm 宽度 | A4 副本 | 80mm 副本 |
|---|---:|---:|---:|---:|---:|
| DEMO-001 | 1 | 1 | 80.0 mm | 1 | 1 |
| DEMO-002 | 1 | 1 | 80.0 mm | 1 | 1 |
| DEMO-003 | 1 | 1 | 80.0 mm | 1 | 1 |
| DEMO-004 | 1 | 1 | 80.0 mm | 1 | 1 |
| DEMO-005 | 1 | 1 | 80.0 mm | 1 | 1 |

## 产物

- 报告 JSON：`/Users/elias/tos-erp/docs/payroll_dry_run.json`
- 目录：`/tmp/payroll_dry_run_2026-11-29`
- VES TXT：`/tmp/payroll_dry_run_2026-11-29/nomina_2026-11-01_2026-11-21_ves.txt`
- USD TXT：`/tmp/payroll_dry_run_2026-11-29/nomina_2026-11-01_2026-11-21_usd.txt`

## 本次未覆盖

- 真实银行模板的固定宽度、账号校验位、批次头尾和上传回执。
- 公司 IVSS 风险等级、LOPCYMAT 费率、ISLR 代扣/AR-I 等公司事实。
- 真实员工、历史工资 cutover、期初福利/预支余额。
- 物理 A4/80mm 打印机、边距、裁切线与扫描回读。

> 本报告只证明隔离 PostgreSQL 上的业务链路和金额对账；不是税务/法律意见，也不能替代公司登记资料。
