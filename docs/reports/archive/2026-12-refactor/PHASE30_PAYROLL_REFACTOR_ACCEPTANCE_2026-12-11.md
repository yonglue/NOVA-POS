# 阶段报告：工资域重构总验收

核对时间：2026-12-11

## 结果

`app/routers/payroll.py`：**2833 → 38 行**，只剩 8 个 `include_router`。
工资域拆成 9 个子路由 + 1 个共享 service，URL、权限码、事务语义均未变化。

| 文件 | 行数 | 职责 |
|---|---|---|
| `payroll.py` | 38 | 装配入口 |
| `payroll_master_data.py` | 736 | 档案/参数/概念 |
| `payroll_periods.py` | 523 | 期间/明细/审批/成本 |
| `payroll_settlements.py` | 470 | 离职结算 |
| `payroll_payments.py` | 356 | 付款/逆转 |
| `payroll_advances.py` | 251 | 预支 |
| `payroll_payslips.py` | 231 | 工资条与周期 PDF |
| `payroll_exports.py` | 226 | 汇总 CSV / 银行 TXT / 留痕 |
| `payroll_benefits.py` | 88 | 福利 |
| `services/payroll_periods.py` | 370 | 期间与付款共用逻辑 |

## 验收矩阵（全部在最终代码上执行）

| 检查 | 结果 |
|---|---|
| 全量后端 pytest | **1404 passed, 11 skipped, 0 failed** |
| 只读守卫路由集合 | 每一步逐条比对，**114 条全程不变** |
| 权限矩阵 + 镜像 | 386 passed（含工资全量用例） |
| 主 Playwright | **121 passed**（4.0m） |
| Smoke Playwright | **18 passed** |
| Reportes/Cashier Playwright | **4 passed** |
| 前端 Vitest | 10 文件 22 passed |
| 前端生产构建 | 通过 |
| 镜像端注册路由 | 124 条，与重构前一致 |

三套 Playwright 合计 **143 个用例**，均在重构完成后重跑通过。

## 未改动的语义（逐条核对过）

- 期间审批 = 权责发生制过账；重开必须给理由且无付款。
- 付款行锁 + 幂等键锁后二次校验；现金付款绑本人 OPEN 班次。
- 逆转只改状态；全部逆转后期间回 `APPROVED`。
- 结算确认不产生现金流水；有付款不能作废。
- `bank-txt` 是 GET 但写 `PayrollBankExport`，400 分支在写之前返回。
- 预支被扣回后不能作废。

## 遗留

- PP9/HKA80 真机验收仍未执行（与本次重构无关）。
- 下一步可转向 POS 大路由或列表页统一。
