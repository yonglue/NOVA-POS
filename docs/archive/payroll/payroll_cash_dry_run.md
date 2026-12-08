# Nómina VE 现金发薪试跑报告

- 日期：2026-11-29
- 隔离库：`tos_payroll_dryrun_cash_20261129`
- 期间：`2026-11-01 → 2026-11-21` · 期间 #1
- 数据：5 名 DEMO 合成员工；按委内瑞拉零售/门店常见薪资结构构造，**不是真实员工**
- 付款：全现金，无银行 TXT、无银行账号
- 结论：**PASS** · 16/16 项通过

## 试跑假设

| 项目 | 采用口径 |
|---|---|
| 员工 | 5 名合成员工：最低工资、中等工资、含 Cestacicket、含美元非工资奖金 |
| 期间 | 2026-11-01 → 2026-11-21（21 天） |
| 汇率 | BCV 100.00 VES/USD |
| 付款 | 全部现金：VES 用 CASH_BS，USD 用 CASH_USD |
| IVSS | 员工 4%，雇主按风险 II 参考 9% |
| LOPCYMAT | 默认 0，未启用；实际费率需 INPSASEL/公司确认 |
| ISLR | 不计算、不代扣；工资条标注“未计算” |
| Cestacicket / 美元奖金 | 按非工资处理；是否进养老金基数待会计确认 |

## 对账摘要

| 项目 | 金额/结果 |
|---|---:|
| 净额 VES | 9,545.71 |
| 净额 USD | 56.00 |
| 工资折合 USD | 151.46 |
| 班次 | #1，开箱→付款→关箱 |
| 银行 TXT | 不使用 |

## 检查项

| 结果 | 检查 | 证据 |
|---|---|---|
| PASS | 建期 | 5 名员工，期间 #1 |
| PASS | 审批与成本过账 | status=APPROVED, cost_status=POSTED, cost_total_usd=172.97 |
| PASS | 期间净额 | VES 9545.71 · USD 56.00 · 折合 USD 151.46 |
| PASS | 工资条 DEMO-001 | A4 1 页，80mm 80.00mm |
| PASS | 工资条 DEMO-002 | A4 1 页，80mm 80.00mm |
| PASS | 工资条 DEMO-003 | A4 1 页，80mm 80.00mm |
| PASS | 工资条 DEMO-004 | A4 1 页，80mm 80.00mm |
| PASS | 工资条 DEMO-005 | A4 1 页，80mm 80.00mm |
| PASS | 发放审计 | A4 5 条，80mm 5 条 |
| PASS | 开箱 | 班次 #1，期初 Bs 9545.71 / USD 56.00 |
| PASS | 全员现金付清 | status=PAID，付款流水 7 条 |
| PASS | 班次工资现金 | 班次统计工资 151.45 USD，工资表折合 151.46 USD |
| PASS | 钱箱应付余额 | 现金 USD 0.00 · Bs 0.00（期初刚好覆盖工资） |
| PASS | 关箱 | 班次 #1 CLOSED，差异 0.00 USD |
| PASS | 审计落库 | bank_export 0（现金不发银行文件），payslip_issue 10，payment 流水 7 |
| PASS | 付款全部现金 | 全部 ACTIVE 流水 affects_cash=True，归属同一班次 |

## 产物

- 报告 JSON：`/Users/elias/tos-erp/docs/payroll_cash_dry_run.json`
- 目录：`/tmp/payroll_cash_dry_run_2026-11-29`

## 本次未覆盖

- 真实员工、真实考勤、历史工资 cutover、期初福利/预支余额。
- 公司 IVSS 风险等级、LOPCYMAT 实际费率、ISLR/AR-I 代扣。
- 物理 A4/80mm 打印、员工现场签字、扫描回读。

> 本报告证明“全现金发薪 + 钱箱对平”的链路在隔离 PostgreSQL 上成立；不是税务/法律意见，也不能替代公司真实数据验收。
